# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Integration test for OpenShellDeploymentBackend against a live gateway.

Mocks only the entities client (feeding a DeploymentConfig directly, like the docker
integration test) and drives the real backend against the OpenShell gateway. Skipped
unless the gateway is reachable.
"""

from __future__ import annotations

import os
import socket
import subprocess
import time
from unittest.mock import AsyncMock, MagicMock, patch
from urllib.parse import urlparse

import pytest
from nemo_deployments_plugin.backends.registry import BACKEND_CLASSES
from nemo_deployments_plugin.constants import MANAGED_BY_LABEL
from nemo_deployments_plugin.entities import Container, ContainerPort, DeploymentConfig

GATEWAY = os.environ.get("OPENSHELL_GATEWAY_ENDPOINT", "http://127.0.0.1:18080")
IMAGE = os.environ.get("OPENSHELL_TEST_IMAGE", "ghcr.io/nvidia/openshell-community/sandboxes/base:latest")


def _gateway_reachable(endpoint: str) -> bool:
    parsed = urlparse(endpoint)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


pytestmark = [
    pytest.mark.skipif("openshell" not in BACKEND_CLASSES, reason="OpenShell backend not registered"),
    pytest.mark.skipif(not _gateway_reachable(GATEWAY), reason=f"OpenShell gateway not reachable at {GATEWAY}"),
]


def _make_backend():
    mock_entities = AsyncMock()
    with (
        patch("nemo_deployments_plugin.backends.openshell.backend.AsyncEntitiesResource"),
        patch("nemo_deployments_plugin.backends.openshell.backend.NemoEntitiesClient", return_value=mock_entities),
    ):
        from nemo_deployments_plugin.backends.openshell.backend import OpenShellDeploymentBackend

        backend = OpenShellDeploymentBackend(MagicMock(), {"gateway_endpoint": GATEWAY, "ready_timeout_seconds": 120})
    backend._entities = mock_entities
    return backend, mock_entities


async def test_openshell_roundtrip_serves_http() -> None:
    backend, mock_entities = _make_backend()
    mock_entities.get.return_value = DeploymentConfig(
        name="rt-cfg",
        workspace="itest",
        containers=[
            Container(
                name="web",
                image=IMAGE,
                command=["python3", "-m", "http.server"],
                args=["8000", "--bind", "0.0.0.0"],
                ports=[ContainerPort(containerPort=8000, name="http")],
            )
        ],
    )

    try:
        created = await backend.create_deployment(
            workspace="itest",
            name="rt",
            config_name="rt-cfg",
            labels={"managed-by": MANAGED_BY_LABEL},
            backend_config={},
        )
        assert created.status in ("STARTING", "READY"), created.status_message
        assert created.endpoints, "expected an exposed endpoint"
        url = created.endpoints[0].url

        status = await backend.read_status(workspace="itest", name="rt")
        assert status.status in ("STARTING", "READY")

        code = "000"
        for _ in range(20):
            proc = subprocess.run(
                ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", url],
                capture_output=True,
                text=True,
            )
            code = proc.stdout.strip()
            if code not in ("000", "502", "503", "504"):
                break
            time.sleep(1)
        assert code == "200", f"served endpoint {url} returned HTTP {code}"

        assert "itest/rt" in await backend.list_managed_deployment_names()
    finally:
        await backend.delete_deployment("itest", "rt")
        backend.shutdown()
