# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Build and generate an OpenShell ``SandboxPolicy`` proto.

Two producers, one proto:

- ``load_sandbox_policy`` reads a hand-written policy YAML (AIRCORE-889).
- ``generate_sandbox_policy`` builds a default-deny policy structurally from a
  sandbox's own filesystem shape + the platform egress it must reach (AIRCORE-891).

Both go through ``build_sandbox_policy`` so the mapping from the documented YAML
shape (``version`` / ``filesystem_policy`` / ``landlock`` / ``process`` /
``network_policies``) to the proto lives in one place. Everything here is a
property of the *sandbox*, not of a deployment: it takes plain structured inputs
and returns a policy, so a future non-deployment consumer (a sandboxed job, a
tool runner) can reuse it without importing deployment types.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from openshell._proto import sandbox_pb2 as sb

# Default filesystem/process shape for a NAT-agent OpenShell image, verified against
# a live gateway (AIRCORE-889): /opt holds the uv-managed interpreter the venv nat
# launcher execs; /workspace is the agent venv; /home/sandbox is the serve workdir
# (NAT writes <cwd>/.tmp); /dev/shm is needed by nat[most]'s Dask cluster (POSIX
# semaphores). These describe the image, so they belong with the sandbox, not the
# deployment.
DEFAULT_READ_ONLY: tuple[str, ...] = ("/usr", "/bin", "/lib", "/etc", "/opt", "/proc", "/dev/urandom", "/var/log")
DEFAULT_READ_WRITE: tuple[str, ...] = ("/workspace", "/home/sandbox", "/sandbox", "/tmp", "/dev/null", "/dev/shm")
DEFAULT_RUN_AS_USER = "sandbox"

# The binary that opens the egress socket for NAT's LLM calls is the venv/uv python,
# NOT curl. The exact uv-managed interpreter path is image/patch-version specific
# (e.g. /opt/uv/python/cpython-3.13.7-.../bin/python3.13); an executor can add it via
# its platform_egress config. AIRCORE-890 tracks an upstream ask for binary path
# prefixes/globs so egress rules need not pin an interpreter patch version.
DEFAULT_EGRESS_BINARIES: tuple[str, ...] = ("/workspace/.venv/bin/python3.13", "/usr/bin/curl")

# Map key for the mandatory platform egress rule. Reserved: injected into every
# policy, so a user rule at this key is overwritten rather than merged.
PLATFORM_EGRESS_KEY = "nemo_platform"


@dataclass(frozen=True)
class SandboxFilesystem:
    """Filesystem + process shape a sandbox image needs to boot and run the agent."""

    read_only: tuple[str, ...] = DEFAULT_READ_ONLY
    read_write: tuple[str, ...] = DEFAULT_READ_WRITE
    include_workdir: bool = True
    run_as_user: str = DEFAULT_RUN_AS_USER
    run_as_group: str = DEFAULT_RUN_AS_USER
    landlock_compatibility: str = "best_effort"


@dataclass(frozen=True)
class PlatformEgress:
    """The one egress a sandbox must always be allowed: the NeMo platform (IGW/entities/files).

    Environment-specific (docker driver -> host.docker.internal:8080; k8s -> the
    platform Service). This is the sole allowed rule in a generated default-deny
    policy, and is re-injected into any static/overridden policy so a deployment can
    never lose its path home.
    """

    host: str
    port: int
    protocol: str = "rest"
    tls: str = ""
    access: str = "full"
    enforcement: str = "enforce"
    binaries: tuple[str, ...] = DEFAULT_EGRESS_BINARIES
    name: str = "nemo-platform-egress"
    key: str = PLATFORM_EGRESS_KEY


def load_policy_dict(path: str) -> dict[str, Any]:
    """Read a policy YAML file and return the parsed mapping (not yet a proto)."""
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"sandbox policy file {path} must contain a YAML mapping")
    return data


def load_sandbox_policy(path: str) -> Any:
    """Read a policy YAML file and return a ``SandboxPolicy`` proto."""
    return build_sandbox_policy(load_policy_dict(path))


def generate_policy_dict(*, filesystem: SandboxFilesystem, egress: PlatformEgress) -> dict[str, Any]:
    """Generate a default-deny policy mapping: only the platform egress rule is allowed."""
    return {
        "version": 1,
        "filesystem_policy": {
            "include_workdir": filesystem.include_workdir,
            "read_only": list(filesystem.read_only),
            "read_write": list(filesystem.read_write),
        },
        "landlock": {"compatibility": filesystem.landlock_compatibility},
        "process": {"run_as_user": filesystem.run_as_user, "run_as_group": filesystem.run_as_group},
        "network_policies": {egress.key: _platform_egress_rule(egress)},
    }


def inject_platform_egress(policy: dict[str, Any], egress: PlatformEgress) -> dict[str, Any]:
    """Ensure the mandatory platform egress rule is present, overwriting any rule at its key.

    Applied to every policy (generated, static YAML, or a future user override) so a
    policy can never sever the sandbox's path back to the platform. Mutates and
    returns ``policy``.
    """
    network = policy.setdefault("network_policies", {})
    if not isinstance(network, dict):
        raise ValueError("network_policies must be a mapping of rule name -> rule")
    network[egress.key] = _platform_egress_rule(egress)
    return policy


def generate_sandbox_policy(*, filesystem: SandboxFilesystem, egress: PlatformEgress) -> Any:
    """Generate a default-deny ``SandboxPolicy`` proto from structured inputs."""
    return build_sandbox_policy(generate_policy_dict(filesystem=filesystem, egress=egress))


_OPENSHELL_INSTALL_HINT = (
    "The 'openshell' package is required to build OpenShell sandbox policies. "
    "Install it with: uv sync --package nemo-deployments-plugin --extra openshell"
)


def _ensure_sb() -> None:
    """Import the openshell sandbox proto lazily and bind it as a module global, so
    this module loads without the optional ``openshell`` package (matching the
    docker/k8s backends). The first policy build triggers this.
    """
    if globals().get("sb") is not None:
        return
    try:
        from openshell._proto import sandbox_pb2 as sb
    except ImportError as exc:
        raise RuntimeError(_OPENSHELL_INSTALL_HINT) from exc
    globals()["sb"] = sb


def build_sandbox_policy(data: dict[str, Any]) -> Any:
    """Build a ``SandboxPolicy`` proto from a parsed policy mapping.

    Accepts both ``filesystem_policy`` (the documented YAML key) and ``filesystem``
    (the proto field name) for the filesystem block.
    """
    _ensure_sb()
    kwargs: dict[str, Any] = {"version": int(data.get("version", 1))}

    filesystem = data.get("filesystem_policy") or data.get("filesystem")
    if filesystem:
        kwargs["filesystem"] = sb.FilesystemPolicy(
            include_workdir=bool(filesystem.get("include_workdir", False)),
            read_only=[str(p) for p in (filesystem.get("read_only") or [])],
            read_write=[str(p) for p in (filesystem.get("read_write") or [])],
        )

    landlock = data.get("landlock")
    if landlock:
        kwargs["landlock"] = sb.LandlockPolicy(compatibility=str(landlock.get("compatibility", "best_effort")))

    process = data.get("process")
    if process:
        kwargs["process"] = sb.ProcessPolicy(
            run_as_user=str(process.get("run_as_user", "")),
            run_as_group=str(process.get("run_as_group", "")),
        )

    network = data.get("network_policies") or {}
    if network:
        kwargs["network_policies"] = {key: _network_rule(key, rule or {}) for key, rule in network.items()}

    return sb.SandboxPolicy(**kwargs)


def _platform_egress_rule(egress: PlatformEgress) -> dict[str, Any]:
    """The platform egress rule in the policy-YAML dict shape (fed to ``_network_rule``)."""
    endpoint: dict[str, Any] = {
        "host": egress.host,
        "port": egress.port,
        "protocol": egress.protocol,
        "enforcement": egress.enforcement,
        "access": egress.access,
    }
    if egress.tls:
        endpoint["tls"] = egress.tls
    return {
        "name": egress.name,
        "endpoints": [endpoint],
        "binaries": [{"path": p} for p in egress.binaries],
    }


def _network_rule(key: str, rule: dict[str, Any]) -> Any:
    endpoints = [
        sb.NetworkEndpoint(
            host=str(endpoint.get("host", "")),
            port=int(endpoint.get("port", 0)),
            protocol=str(endpoint.get("protocol", "")),
            tls=str(endpoint.get("tls", "")),
            enforcement=str(endpoint.get("enforcement", "")),
            access=str(endpoint.get("access", "")),
        )
        for endpoint in (rule.get("endpoints") or [])
    ]
    binaries = [sb.NetworkBinary(path=str(binary.get("path", ""))) for binary in (rule.get("binaries") or [])]
    return sb.NetworkPolicyRule(name=str(rule.get("name", key)), endpoints=endpoints, binaries=binaries)
