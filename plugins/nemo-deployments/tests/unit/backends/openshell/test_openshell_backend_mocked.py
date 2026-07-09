# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Mocked-stub unit tests for OpenShellDeploymentBackend."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import grpc
import pytest
from nemo_deployments_plugin.backends.labels import (
    DEPLOYMENT_NAME_LABEL,
    DEPLOYMENT_WORKSPACE_LABEL,
    MANAGED_BY_KEY,
)
from nemo_deployments_plugin.backends.openshell._proto import openshell_pb2 as pb
from nemo_deployments_plugin.backends.openshell.backend import OpenShellDeploymentBackend, _sandbox_name
from nemo_deployments_plugin.backends.registry import BACKEND_CLASSES
from nemo_deployments_plugin.constants import MANAGED_BY_LABEL
from nemo_deployments_plugin.entities import Container, ContainerPort, DeploymentConfig


class FakeRpcError(grpc.RpcError):
    def __init__(self, code: grpc.StatusCode, details: str = "boom") -> None:
        self._code = code
        self._details = details

    def code(self) -> grpc.StatusCode:
        return self._code

    def details(self) -> str:
        return self._details


def _not_found() -> FakeRpcError:
    return FakeRpcError(grpc.StatusCode.NOT_FOUND, "missing")


def _sandbox(phase: int, *, sandbox_id: str = "sid", labels: dict | None = None) -> MagicMock:
    return MagicMock(
        sandbox=MagicMock(
            metadata=MagicMock(id=sandbox_id, labels=labels or {}),
            status=MagicMock(phase=phase, conditions=[]),
        )
    )


def _config(
    *,
    command: tuple[str, ...] = ("python3", "-m", "http.server"),
    args: tuple[str, ...] = ("8000",),
    with_port: bool = True,
) -> DeploymentConfig:
    ports = [ContainerPort(containerPort=8000, name="http")] if with_port else []
    return DeploymentConfig(
        name="cfg1",
        workspace="default",
        containers=[Container(name="web", image="img:latest", command=list(command), args=list(args), ports=ports)],
    )


def test_registry_contains_openshell() -> None:
    assert BACKEND_CLASSES["openshell"] is OpenShellDeploymentBackend


def test_sandbox_name_within_limit_and_deterministic() -> None:
    name = _sandbox_name("a-long-workspace-name", "a-long-deployment-name")
    assert name.startswith("nmp-")
    assert len(name) <= 28
    assert name == _sandbox_name("a-long-workspace-name", "a-long-deployment-name")
    assert name != _sandbox_name("other", "name")


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (pb.SANDBOX_PHASE_READY, "READY"),
        (pb.SANDBOX_PHASE_PROVISIONING, "STARTING"),
        (pb.SANDBOX_PHASE_ERROR, "FAILED"),
        (pb.SANDBOX_PHASE_DELETING, "DELETING"),
    ],
)
async def test_read_status_maps_phase(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock, phase: int, expected: str
) -> None:
    mock_stub.GetSandbox.return_value = _sandbox(phase)
    update = await openshell_backend.read_status(workspace="default", name="srv")
    assert update.status == expected


async def test_read_status_includes_exposed_endpoints(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock
) -> None:
    mock_stub.GetSandbox.return_value = _sandbox(pb.SANDBOX_PHASE_READY)
    svc = MagicMock(url="http://nmp-x--http.openshell.localhost:18080/")
    svc.endpoint.service_name = "http"
    mock_stub.ListServices.return_value = MagicMock(services=[svc])

    update = await openshell_backend.read_status(workspace="default", name="srv")

    assert update.status == "READY"
    assert [e.url for e in update.endpoints] == ["http://nmp-x--http.openshell.localhost:18080/"]
    assert update.endpoints[0].name == "http"


async def test_read_status_not_found_is_lost(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock
) -> None:
    mock_stub.GetSandbox.side_effect = _not_found()
    update = await openshell_backend.read_status(workspace="default", name="srv")
    assert update.status == "LOST"


async def test_create_requires_serve_command(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock, mock_entities: AsyncMock
) -> None:
    mock_stub.GetSandbox.side_effect = _not_found()  # not already present
    mock_entities.get.return_value = _config(command=(), args=())
    update = await openshell_backend.create_deployment(
        workspace="default", name="srv", config_name="cfg1", labels={}, backend_config={}
    )
    assert update.status == "FAILED"
    assert "command" in update.status_message


async def test_create_happy_path_starts_and_exposes(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock, mock_entities: AsyncMock
) -> None:
    mock_entities.get.return_value = _config()
    # first GetSandbox = idempotency probe (absent), second = _wait_ready (READY)
    mock_stub.GetSandbox.side_effect = [_not_found(), _sandbox(pb.SANDBOX_PHASE_READY)]
    mock_stub.CreateSandbox.return_value = MagicMock()
    exit_event = MagicMock()
    exit_event.HasField.return_value = True
    exit_event.exit.exit_code = 0
    mock_stub.ExecSandbox.return_value = [exit_event]
    mock_stub.ExposeService.return_value = MagicMock(url="http://nmp-abc--http.openshell.localhost:18080/")

    update = await openshell_backend.create_deployment(
        workspace="default", name="srv", config_name="cfg1", labels={"managed-by": MANAGED_BY_LABEL}, backend_config={}
    )

    assert update.status == "STARTING"
    assert [e.url for e in update.endpoints] == ["http://nmp-abc--http.openshell.localhost:18080/"]
    mock_stub.CreateSandbox.assert_called_once()
    mock_stub.ExecSandbox.assert_called_once()
    mock_stub.ExposeService.assert_called_once()


async def test_create_fails_when_not_ready_in_time(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock, mock_entities: AsyncMock
) -> None:
    openshell_backend._executor_config.ready_timeout_seconds = 1
    mock_entities.get.return_value = _config()
    mock_stub.GetSandbox.side_effect = [_not_found()] + [_sandbox(pb.SANDBOX_PHASE_ERROR)] * 5
    mock_stub.CreateSandbox.return_value = MagicMock()

    update = await openshell_backend.create_deployment(
        workspace="default", name="srv", config_name="cfg1", labels={}, backend_config={}
    )
    assert update.status == "FAILED"
    mock_stub.ExecSandbox.assert_not_called()


async def test_delete_idempotent_when_missing(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock
) -> None:
    mock_stub.DeleteSandbox.side_effect = _not_found()
    update = await openshell_backend.delete_deployment("default", "srv")
    assert update.status == "SUCCEEDED"


async def test_list_managed_deployment_names(
    openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock
) -> None:
    sandbox = MagicMock(
        metadata=MagicMock(
            labels={
                MANAGED_BY_KEY: MANAGED_BY_LABEL,
                DEPLOYMENT_WORKSPACE_LABEL: "default",
                DEPLOYMENT_NAME_LABEL: "srv",
            }
        )
    )
    mock_stub.ListSandboxes.return_value = MagicMock(sandboxes=[sandbox])
    names = await openshell_backend.list_managed_deployment_names()
    assert names == ["default/srv"]


async def test_get_logs_formats_lines(openshell_backend: OpenShellDeploymentBackend, mock_stub: MagicMock) -> None:
    mock_stub.GetSandbox.return_value = _sandbox(pb.SANDBOX_PHASE_READY, sandbox_id="sid")
    log_line = MagicMock(source="sandbox")
    log_line.message = "serving on 8000"
    mock_stub.GetSandboxLogs.return_value = MagicMock(logs=[log_line], buffer_total=1)

    result = await openshell_backend.get_logs(workspace="default", name="srv", tail=10)
    assert result.lines == ["[sandbox] serving on 8000"]


async def test_create_volume_unsupported(openshell_backend: OpenShellDeploymentBackend) -> None:
    update = await openshell_backend.create_volume(
        workspace="default", name="data", size="1Gi", access_modes=["ReadWriteOnce"], backend_config={}
    )
    assert update.status == "FAILED"
