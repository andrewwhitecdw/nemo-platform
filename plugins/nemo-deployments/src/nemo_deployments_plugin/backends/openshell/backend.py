# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""OpenShell substrate backend for the deployments plugin.

Runs a deployment as an OpenShell sandbox: create the sandbox from the container
image, launch the serve command as a detached process (the supervisor is PID 1, so
the workload is started via ``ExecSandbox`` rather than the image entrypoint), and
publish each container port with ``ExposeService`` to obtain a gateway-routable URL.

Lifecycle wiring against the OpenShell gRPC surface (AIRCORE-887); the proto stubs and
gRPC client come from the ``openshell`` SDK (``openshell._proto``). Each sandbox gets
a ``SandboxPolicy`` (AIRCORE-891): either a hand-written YAML (``default_policy_path``)
or a generated default-deny policy built from the platform egress + the sandbox
filesystem defaults, with the platform egress rule always injected as mandatory so
the agent's own fs paths and its path back to the platform are permitted. Not yet
covered and tracked separately:
- persistent volumes;
- supervisor-managed (restartable) workload command — the detached exec is not
  supervised, so deployment-level health relies on the reconciler.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import shlex
import time
from typing import TYPE_CHECKING, Any, cast

from nemo_deployments_plugin.backends.base import BackendStatusUpdate, DeploymentBackend, LogResult, VolumeStatusUpdate
from nemo_deployments_plugin.backends.labels import (
    DEPLOYMENT_NAME_LABEL,
    DEPLOYMENT_WORKSPACE_LABEL,
    MANAGED_BY_KEY,
    deployment_identity_labels,
    managed_by_label_selector,
)
from nemo_deployments_plugin.backends.openshell.config import OpenShellExecutorConfig
from nemo_deployments_plugin.backends.openshell.policy import (
    DEFAULT_EGRESS_BINARIES,
    PlatformEgress,
    SandboxFilesystem,
    build_sandbox_policy,
    generate_policy_dict,
    inject_platform_egress,
    load_policy_dict,
)
from nemo_deployments_plugin.constants import MANAGED_BY_LABEL
from nemo_deployments_plugin.entities import Container, DeploymentConfig
from nemo_deployments_plugin.types import DeploymentStatus, Endpoint
from nemo_platform.resources.entities import AsyncEntitiesResource
from nemo_platform_plugin.entity_client import NemoEntitiesClient, NemoEntityNotFoundError

if TYPE_CHECKING:
    import grpc
    from openshell._proto import openshell_pb2 as pb
    from openshell._proto import openshell_pb2_grpc as pb_grpc

logger = logging.getLogger(__name__)

_OPENSHELL_INSTALL_HINT = (
    "The 'openshell' package is required for OpenShellDeploymentBackend. "
    "Install it with: uv sync --package nemo-deployments-plugin --extra openshell"
)

_SERVE_LOG = "/tmp/nemo-serve.log"

# Cached on first status read; needs the proto enums so it cannot be built at import
# time (see _ensure_openshell). None until built.
_PHASE_TO_STATUS: dict[int, DeploymentStatus] | None = None


def _ensure_openshell() -> None:
    """Import grpc + the openshell proto stubs, binding them as module globals.

    Deferred so importing this backend (and the registry that eagerly imports it)
    does not require the optional ``openshell`` package, matching the docker/k8s
    backends. Only ``TYPE_CHECKING`` imports the names, so the type checker sees pure
    modules (never ``None``); the runtime binding lives in ``globals()``. Constructing
    the backend calls this and raises a clear error when the package is absent.
    """
    if globals().get("pb") is not None:
        return
    try:
        import grpc
        from openshell._proto import openshell_pb2 as pb
        from openshell._proto import openshell_pb2_grpc as pb_grpc
    except ImportError as exc:
        raise RuntimeError(_OPENSHELL_INSTALL_HINT) from exc
    globals().update(grpc=grpc, pb=pb, pb_grpc=pb_grpc)


def _phase_to_status(phase: int) -> DeploymentStatus:
    global _PHASE_TO_STATUS
    if _PHASE_TO_STATUS is None:
        _PHASE_TO_STATUS = {
            pb.SANDBOX_PHASE_UNSPECIFIED: "UNKNOWN",
            pb.SANDBOX_PHASE_PROVISIONING: "STARTING",
            pb.SANDBOX_PHASE_READY: "READY",
            pb.SANDBOX_PHASE_ERROR: "FAILED",
            pb.SANDBOX_PHASE_DELETING: "DELETING",
            pb.SANDBOX_PHASE_UNKNOWN: "UNKNOWN",
        }
    return _PHASE_TO_STATUS.get(phase, "UNKNOWN")


class OpenShellDeploymentBackend(DeploymentBackend):
    """Manage deployments as OpenShell sandboxes via the gateway gRPC API."""

    def init(self) -> None:
        _ensure_openshell()
        self._executor_config = OpenShellExecutorConfig.model_validate(self._config)
        self._entities = NemoEntitiesClient(AsyncEntitiesResource(self._sdk))
        # Build the policy once (fail fast on a bad path/shape). The gateway default
        # policy would not permit the agent's own exec paths, so we always apply one.
        self._policy = self._build_executor_policy()
        self._channel = self._create_channel()
        self._stub = pb_grpc.OpenShellStub(self._channel)

    def _build_executor_policy(self) -> Any:
        """The SandboxPolicy applied to created sandboxes.

        A hand-written YAML (``default_policy_path``) if given, else a generated
        default-deny policy. Either way the mandatory platform egress rule is
        injected so the sandbox can always reach the platform (AIRCORE-891).
        """
        cfg = self._executor_config.platform_egress
        egress = PlatformEgress(
            host=cfg.host,
            port=cfg.port,
            protocol=cfg.protocol,
            tls=cfg.tls,
            access=cfg.access,
            binaries=tuple(cfg.binaries) or DEFAULT_EGRESS_BINARIES,
        )
        path = self._executor_config.default_policy_path
        if path:
            policy_dict = load_policy_dict(path)
        else:
            policy_dict = generate_policy_dict(filesystem=SandboxFilesystem(), egress=egress)
        inject_platform_egress(policy_dict, egress)
        return build_sandbox_policy(policy_dict)

    def _create_channel(self) -> grpc.Channel:
        target = self._executor_config.grpc_target()
        if self._executor_config.use_insecure():
            return grpc.insecure_channel(target)
        tls = self._executor_config.tls
        ca = client_cert = client_key = None
        if tls is not None:
            ca = _read_bytes(tls.ca_cert_path)
            client_cert = _read_bytes(tls.client_cert_path)
            client_key = _read_bytes(tls.client_key_path)
        credentials = grpc.ssl_channel_credentials(
            root_certificates=ca,
            private_key=client_key,
            certificate_chain=client_cert,
        )
        return grpc.secure_channel(target, credentials)

    def shutdown(self) -> None:
        channel = getattr(self, "_channel", None)
        if channel is not None:
            channel.close()

    async def _load_deployment_config(self, workspace: str, config_name: str) -> DeploymentConfig:
        return await self._entities.get(DeploymentConfig, config_name, workspace=workspace)

    async def create_deployment(
        self,
        *,
        workspace: str,
        name: str,
        config_name: str,
        labels: dict[str, str],
        backend_config: dict[str, Any],
    ) -> BackendStatusUpdate:
        del backend_config  # per-deployment openshell overrides: needs entity field + SDK regen (follow-up)
        sandbox_nm = _sandbox_name(workspace, name)

        existing = await self._try_get_sandbox(sandbox_nm)
        if existing is not None:
            if _sandbox_matches(existing, workspace, name):
                return await self.read_status(workspace=workspace, name=name)
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"Sandbox name collision: {sandbox_nm} exists with different labels",
            )

        try:
            config = await self._load_deployment_config(workspace, config_name)
        except NemoEntityNotFoundError:
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"DeploymentConfig '{config_name}' not found in workspace '{workspace}'",
            )
        except Exception as exc:
            logger.exception("Failed to load deployment config %s/%s", workspace, config_name)
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"Failed to load deployment config: {exc}",
            )

        if not config.containers:
            return BackendStatusUpdate(status="FAILED", status_message="DeploymentConfig has no containers")
        container = config.containers[0]
        if not container.image:
            return BackendStatusUpdate(status="FAILED", status_message="containers[0].image is required")

        serve_command = list(container.command) + list(container.args)
        if not serve_command:
            return BackendStatusUpdate(
                status="FAILED",
                status_message=(
                    "openshell backend requires containers[0].command (the serve command); "
                    "the image entrypoint is not run by the sandbox supervisor"
                ),
            )

        env = {e.name: e.value for e in container.env if e.value is not None}
        all_labels = {
            **labels,
            **config.labels,
            **deployment_identity_labels(
                workspace,
                name,
                config.restart_policy,
                config_name=config_name,
                backoff_limit=config.backoff_limit,
            ),
        }

        template = pb.SandboxTemplate(image=container.image, environment=env, labels=all_labels)
        spec = pb.SandboxSpec(template=template, environment=env, policy=self._policy)
        request = pb.CreateSandboxRequest(spec=spec, name=sandbox_nm, labels=all_labels)

        try:
            await self._unary(self._stub.CreateSandbox, request)
        except grpc.RpcError as exc:
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"CreateSandbox failed: {_rpc_detail(exc)}",
            )

        # The supervisor runs the workload via ExecSandbox, so the sandbox must be READY
        # before we launch the serve command.
        sandbox, not_ready = await self._wait_ready(sandbox_nm)
        if not_ready is not None:
            return not_ready
        assert sandbox is not None  # _wait_ready returns a sandbox whenever not_ready is None
        sandbox_id = sandbox.metadata.id or sandbox_nm

        serve = shlex.join(serve_command)
        launch = f"setsid {serve} >{_SERVE_LOG} 2>&1 </dev/null &"
        workdir = self._executor_config.serve_workdir
        if workdir:
            launch = f"cd {shlex.quote(workdir)} && {launch}"
        try:
            await self._exec_detached(sandbox_id, ["/bin/sh", "-lc", launch])
        except grpc.RpcError as exc:
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"Failed to launch serve command: {_rpc_detail(exc)}",
            )

        try:
            endpoints = await self._expose_ports(sandbox_nm, container)
        except grpc.RpcError as exc:
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"ExposeService failed: {_rpc_detail(exc)}",
            )

        return BackendStatusUpdate(
            status="STARTING",
            status_message=f"Sandbox {sandbox_nm} created; serve command launched",
            endpoints=endpoints,
        )

    async def read_status(self, *, workspace: str, name: str) -> BackendStatusUpdate:
        sandbox_nm = _sandbox_name(workspace, name)
        try:
            response = await self._unary(self._stub.GetSandbox, pb.GetSandboxRequest(name=sandbox_nm))
        except grpc.RpcError as exc:
            if _rpc_code(exc) == grpc.StatusCode.NOT_FOUND:
                return BackendStatusUpdate(status="LOST", status_message=f"Sandbox {sandbox_nm} not found")
            return BackendStatusUpdate(
                status="UNKNOWN",
                status_message=f"GetSandbox error: {_rpc_detail(exc)}",
                error_details={"error": _rpc_detail(exc), "sandbox": sandbox_nm},
            )

        phase = response.sandbox.status.phase
        status = _phase_to_status(phase)
        message = _condition_message(response.sandbox.status) or f"Sandbox phase {pb.SandboxPhase.Name(phase)}"
        # Re-derive endpoints on every poll: the reconciler overwrites the deployment's
        # endpoints from each read_status, so they must be returned here (not only on create).
        endpoints = await self._list_endpoints(sandbox_nm) if status in ("READY", "STARTING") else []
        return BackendStatusUpdate(status=status, status_message=message, endpoints=endpoints)

    async def delete_deployment(self, workspace: str, name: str) -> BackendStatusUpdate:
        sandbox_nm = _sandbox_name(workspace, name)
        try:
            await self._unary(self._stub.DeleteSandbox, pb.DeleteSandboxRequest(name=sandbox_nm))
        except grpc.RpcError as exc:
            if _rpc_code(exc) == grpc.StatusCode.NOT_FOUND:
                return BackendStatusUpdate(
                    status="SUCCEEDED",
                    status_message=f"Sandbox {sandbox_nm} already gone",
                )
            return BackendStatusUpdate(
                status="FAILED",
                status_message=f"DeleteSandbox failed: {_rpc_detail(exc)}",
            )
        return BackendStatusUpdate(status="SUCCEEDED", status_message=f"Sandbox {sandbox_nm} deleted")

    async def list_managed_deployment_names(self) -> list[str]:
        request = pb.ListSandboxesRequest(label_selector=managed_by_label_selector())
        try:
            response = await self._unary(self._stub.ListSandboxes, request)
        except grpc.RpcError:
            logger.warning("Failed to list managed sandboxes", exc_info=True)
            return []

        seen: set[str] = set()
        for sandbox in response.sandboxes:
            sandbox_labels = dict(sandbox.metadata.labels)
            if sandbox_labels.get(MANAGED_BY_KEY) != MANAGED_BY_LABEL:
                continue
            ws = sandbox_labels.get(DEPLOYMENT_WORKSPACE_LABEL)
            dep_name = sandbox_labels.get(DEPLOYMENT_NAME_LABEL)
            if ws and dep_name:
                seen.add(f"{ws}/{dep_name}")
        return sorted(seen)

    async def get_logs(self, *, workspace: str, name: str, tail: int = 100) -> LogResult:
        sandbox_nm = _sandbox_name(workspace, name)
        try:
            sandbox = await self._unary(self._stub.GetSandbox, pb.GetSandboxRequest(name=sandbox_nm))
            sandbox_id = sandbox.sandbox.metadata.id or sandbox_nm
            response = await self._unary(
                self._stub.GetSandboxLogs,
                pb.GetSandboxLogsRequest(sandbox_id=sandbox_id, lines=tail),
            )
        except grpc.RpcError as exc:
            if _rpc_code(exc) == grpc.StatusCode.NOT_FOUND:
                return LogResult(lines=[f"Sandbox {sandbox_nm} not found"])
            return LogResult(lines=[f"Failed to fetch logs: {_rpc_detail(exc)}"])
        lines = [_format_log_line(line) for line in response.logs]
        return LogResult(lines=lines, truncated=response.buffer_total > len(lines))

    async def create_volume(
        self,
        *,
        workspace: str,
        name: str,
        size: str,
        access_modes: list[str],
        backend_config: dict[str, Any],
    ) -> VolumeStatusUpdate:
        del workspace, name, size, access_modes, backend_config
        return VolumeStatusUpdate(
            status="FAILED",
            status_message="Volumes are not yet supported by the openshell backend",
        )

    async def read_volume_status(
        self,
        *,
        workspace: str,
        name: str,
        backend_config: dict[str, Any] | None = None,
    ) -> VolumeStatusUpdate:
        del workspace, name, backend_config
        return VolumeStatusUpdate(
            status="FAILED",
            status_message="Volumes are not yet supported by the openshell backend",
        )

    async def delete_volume(
        self,
        workspace: str,
        name: str,
        *,
        backend_config: dict[str, Any] | None = None,
    ) -> VolumeStatusUpdate:
        del workspace, name, backend_config
        return VolumeStatusUpdate(status="RELEASED", status_message="No openshell volume to delete")

    # --- helpers ---

    async def _unary(self, method: Any, request: Any) -> Any:
        return await asyncio.to_thread(method, request, timeout=self._executor_config.request_timeout_seconds)

    async def _wait_ready(self, sandbox_nm: str) -> tuple[Any | None, BackendStatusUpdate | None]:
        """Poll GetSandbox until READY. Returns (sandbox, None) on success, (None, failed) otherwise."""
        deadline = time.monotonic() + self._executor_config.ready_timeout_seconds
        last_phase = ""
        while time.monotonic() < deadline:
            try:
                response = await self._unary(self._stub.GetSandbox, pb.GetSandboxRequest(name=sandbox_nm))
            except grpc.RpcError as exc:
                return None, BackendStatusUpdate(
                    status="FAILED", status_message=f"GetSandbox during provisioning failed: {_rpc_detail(exc)}"
                )
            phase = response.sandbox.status.phase
            if phase == pb.SANDBOX_PHASE_READY:
                return response.sandbox, None
            if phase == pb.SANDBOX_PHASE_ERROR:
                message = _condition_message(response.sandbox.status) or "Sandbox entered ERROR phase"
                return None, BackendStatusUpdate(status="FAILED", status_message=message)
            last_phase = pb.SandboxPhase.Name(phase)
            await asyncio.sleep(1.0)
        return None, BackendStatusUpdate(
            status="FAILED",
            status_message=(
                f"Sandbox {sandbox_nm} not ready within "
                f"{self._executor_config.ready_timeout_seconds}s (last phase {last_phase})"
            ),
        )

    async def _try_get_sandbox(self, sandbox_nm: str) -> Any | None:
        try:
            response = await self._unary(self._stub.GetSandbox, pb.GetSandboxRequest(name=sandbox_nm))
        except grpc.RpcError as exc:
            if _rpc_code(exc) == grpc.StatusCode.NOT_FOUND:
                return None
            raise
        return response.sandbox

    async def _exec_detached(self, sandbox_id: str, command: list[str]) -> int | None:
        timeout = self._executor_config.request_timeout_seconds
        request = pb.ExecSandboxRequest(sandbox_id=sandbox_id, command=command, timeout_seconds=timeout)

        def _drain() -> int | None:
            exit_code: int | None = None
            for event in self._stub.ExecSandbox(request, timeout=timeout):
                if event.HasField("exit"):
                    exit_code = event.exit.exit_code
            return exit_code

        return await asyncio.to_thread(_drain)

    async def _list_endpoints(self, sandbox_nm: str) -> list[Endpoint]:
        """Return the sandbox's currently exposed services as endpoints."""
        try:
            response = await self._unary(self._stub.ListServices, pb.ListServicesRequest(sandbox=sandbox_nm))
        except grpc.RpcError:
            logger.warning("Failed to list services for sandbox %s", sandbox_nm, exc_info=True)
            return []
        return [Endpoint(name=svc.endpoint.service_name, url=svc.url, protocol="http") for svc in response.services]

    async def _expose_ports(self, sandbox_nm: str, container: Container) -> list[Endpoint]:
        endpoints: list[Endpoint] = []
        for port in container.ports:
            service = port.name or f"port-{port.container_port}"
            request = pb.ExposeServiceRequest(
                sandbox=sandbox_nm,
                service=service,
                target_port=port.container_port,
            )
            response = await self._unary(self._stub.ExposeService, request)
            endpoints.append(Endpoint(name=service, url=response.url, protocol="http"))
        return endpoints


def _sandbox_name(workspace: str, name: str) -> str:
    """OpenShell sandbox name, <=28 chars for service routing.

    OpenShell rejects longer names for service routing, so we cannot reuse the shared
    ``dep-<ws>-<name>-<hash>`` scheme. The human-readable workspace/name mapping is carried
    in identity labels (used by list/idempotency), not the sandbox name.
    """
    digest = hashlib.blake2s(f"{workspace}/{name}".encode(), digest_size=8).hexdigest()
    return f"nmp-{digest}"


def _sandbox_matches(sandbox: Any, workspace: str, name: str) -> bool:
    sandbox_labels = dict(sandbox.metadata.labels)
    return (
        sandbox_labels.get(MANAGED_BY_KEY) == MANAGED_BY_LABEL
        and sandbox_labels.get(DEPLOYMENT_WORKSPACE_LABEL) == workspace
        and sandbox_labels.get(DEPLOYMENT_NAME_LABEL) == name
    )


def _condition_message(status: Any) -> str:
    for condition in reversed(status.conditions):
        if condition.message:
            return condition.message
    return ""


def _format_log_line(line: Any) -> str:
    source = getattr(line, "source", "")
    message = getattr(line, "message", "") or getattr(line, "line", "")
    return f"[{source}] {message}".strip() if source else str(message)


def _rpc_code(exc: grpc.RpcError) -> grpc.StatusCode | None:
    getter = getattr(exc, "code", None)
    if not callable(getter):
        return None
    return cast("grpc.StatusCode", getter())


def _rpc_detail(exc: grpc.RpcError) -> str:
    code = _rpc_code(exc)
    details_getter = getattr(exc, "details", None)
    details = details_getter() if callable(details_getter) else str(exc)
    return f"{code.name if code is not None else 'UNKNOWN'}: {details}"


def _read_bytes(path: str | None) -> bytes | None:
    if not path:
        return None
    with open(path, "rb") as handle:
        return handle.read()
