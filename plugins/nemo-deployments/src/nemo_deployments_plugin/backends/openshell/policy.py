# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Build an OpenShell ``SandboxPolicy`` proto from the policy YAML shape.

AIRCORE-889 applies a static policy handed to the executor (a YAML file path);
AIRCORE-891 will *generate* the policy structurally from a deployment's needs.
Both produce the same ``SandboxPolicy`` proto, so the mapping from the documented
policy YAML (``version`` / ``filesystem_policy`` / ``landlock`` / ``process`` /
``network_policies``) to the proto lives here, in one place.
"""

from __future__ import annotations

from typing import Any

import yaml
from nemo_deployments_plugin.backends.openshell._proto import sandbox_pb2 as sb


def load_sandbox_policy(path: str) -> Any:
    """Read a policy YAML file and return a ``SandboxPolicy`` proto."""
    with open(path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"sandbox policy file {path} must contain a YAML mapping")
    return build_sandbox_policy(data)


def build_sandbox_policy(data: dict[str, Any]) -> Any:
    """Build a ``SandboxPolicy`` proto from a parsed policy mapping.

    Accepts both ``filesystem_policy`` (the documented YAML key) and ``filesystem``
    (the proto field name) for the filesystem block.
    """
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
