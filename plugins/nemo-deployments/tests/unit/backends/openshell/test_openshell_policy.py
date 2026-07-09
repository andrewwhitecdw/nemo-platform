# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for the policy YAML -> SandboxPolicy proto builder."""

from __future__ import annotations

from pathlib import Path

from nemo_deployments_plugin.backends.openshell.policy import build_sandbox_policy, load_sandbox_policy

_FULL = {
    "version": 1,
    "filesystem_policy": {
        "include_workdir": True,
        "read_only": ["/usr", "/opt"],
        "read_write": ["/home/sandbox", "/dev/shm"],
    },
    "landlock": {"compatibility": "best_effort"},
    "process": {"run_as_user": "sandbox", "run_as_group": "sandbox"},
    "network_policies": {
        "igw": {
            "name": "nemo-igw",
            "endpoints": [
                {
                    "host": "host.docker.internal",
                    "port": 8080,
                    "protocol": "rest",
                    "enforcement": "enforce",
                    "access": "full",
                }
            ],
            "binaries": [{"path": "/usr/bin/curl"}, {"path": "/workspace/.venv/bin/python3.13"}],
        }
    },
}


def test_build_sandbox_policy_full() -> None:
    policy = build_sandbox_policy(_FULL)

    assert policy.version == 1
    assert policy.filesystem.include_workdir is True
    assert list(policy.filesystem.read_only) == ["/usr", "/opt"]
    assert "/dev/shm" in policy.filesystem.read_write
    assert policy.landlock.compatibility == "best_effort"
    assert policy.process.run_as_user == "sandbox"
    assert policy.process.run_as_group == "sandbox"

    assert "igw" in policy.network_policies
    rule = policy.network_policies["igw"]
    assert rule.name == "nemo-igw"
    assert rule.endpoints[0].host == "host.docker.internal"
    assert rule.endpoints[0].port == 8080
    assert rule.endpoints[0].access == "full"
    assert [b.path for b in rule.binaries] == ["/usr/bin/curl", "/workspace/.venv/bin/python3.13"]


def test_build_sandbox_policy_minimal() -> None:
    policy = build_sandbox_policy({})
    assert policy.version == 1
    assert not policy.filesystem.read_only
    assert not policy.network_policies


def test_build_sandbox_policy_accepts_filesystem_alias() -> None:
    # proto field name 'filesystem' is accepted as well as the YAML 'filesystem_policy'
    policy = build_sandbox_policy({"filesystem": {"read_write": ["/tmp"]}})
    assert list(policy.filesystem.read_write) == ["/tmp"]


def test_load_sandbox_policy_reads_yaml(tmp_path: Path) -> None:
    policy_file = tmp_path / "policy.yaml"
    policy_file.write_text(
        "version: 1\nprocess:\n  run_as_user: sandbox\n  run_as_group: sandbox\n",
        encoding="utf-8",
    )
    policy = load_sandbox_policy(str(policy_file))
    assert policy.process.run_as_user == "sandbox"
