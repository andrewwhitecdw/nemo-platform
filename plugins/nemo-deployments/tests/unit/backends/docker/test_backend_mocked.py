# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Mocked docker client tests for DockerDeploymentBackend."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from backends.docker.docker_helpers import container_attrs, sample_config
from docker.errors import APIError, NotFound
from nemo_deployments_plugin.backends.docker.backend import DockerDeploymentBackend
from nemo_deployments_plugin.backends.labels import (
    CONFIG_NAME_LABEL,
    DEPLOYMENT_NAME_LABEL,
    DEPLOYMENT_WORKSPACE_LABEL,
    RESTART_POLICY_LABEL,
)
from nemo_deployments_plugin.constants import MANAGED_BY_LABEL
from nemo_deployments_plugin.entities import ContainerPort, Deployment, DeploymentConfig


def _gpu_config(*, with_port: bool = False) -> DeploymentConfig:
    config = sample_config()
    config.containers[0].resources.limits["nvidia.com/gpu"] = "1"
    if with_port:
        config.containers[0].ports = [ContainerPort(containerPort=8080)]
    return config


def _install_gpu_pool(docker_backend: DockerDeploymentBackend) -> MagicMock:
    gpu_pool = MagicMock()
    gpu_pool.allocate_gpu.return_value = [0]
    docker_backend._gpu_pool = gpu_pool
    return gpu_pool


@pytest.mark.asyncio
async def test_create_deployment_starts_container(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = sample_config()
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    mock_docker_client.containers.run.return_value = MagicMock(id="abc123")

    update = await docker_backend.create_deployment(
        workspace="default",
        name="srv",
        config_name="cfg1",
        labels={"managed-by": MANAGED_BY_LABEL},
        backend_config={},
    )

    assert update.status == "STARTING"
    mock_docker_client.containers.run.assert_called_once()
    mock_entities.get.assert_awaited()


@pytest.mark.asyncio
async def test_create_deployment_keeps_gpu_allocation_after_container_starts(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = _gpu_config()
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    gpu_pool = _install_gpu_pool(docker_backend)

    update = await docker_backend.create_deployment(
        workspace="default",
        name="srv",
        config_name="cfg1",
        labels={"managed-by": MANAGED_BY_LABEL},
        backend_config={},
    )

    assert update.status == "STARTING"
    gpu_pool.release_gpu.assert_not_called()


@pytest.mark.asyncio
async def test_create_deployment_releases_gpu_when_port_lookup_raises(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = _gpu_config(with_port=True)
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    gpu_pool = _install_gpu_pool(docker_backend)

    with (
        patch(
            "nemo_deployments_plugin.backends.docker.backend.find_available_port",
            new=AsyncMock(side_effect=RuntimeError("port lookup failed")),
        ),
        pytest.raises(RuntimeError, match="port lookup failed"),
    ):
        await docker_backend.create_deployment(
            workspace="default",
            name="srv",
            config_name="cfg1",
            labels={"managed-by": MANAGED_BY_LABEL},
            backend_config={},
        )

    gpu_pool.release_gpu.assert_called_once_with("default/srv")


@pytest.mark.asyncio
async def test_create_deployment_releases_gpu_when_argument_construction_raises(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = _gpu_config()
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    gpu_pool = _install_gpu_pool(docker_backend)

    with (
        patch(
            "nemo_deployments_plugin.backends.docker.backend.build_volume_bindings",
            side_effect=RuntimeError("volume binding failed"),
        ),
        pytest.raises(RuntimeError, match="volume binding failed"),
    ):
        await docker_backend.create_deployment(
            workspace="default",
            name="srv",
            config_name="cfg1",
            labels={"managed-by": MANAGED_BY_LABEL},
            backend_config={},
        )

    gpu_pool.release_gpu.assert_called_once_with("default/srv")


@pytest.mark.asyncio
async def test_create_deployment_releases_gpu_when_image_pull_raises(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = _gpu_config()
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    mock_docker_client.images.pull.side_effect = RuntimeError("image pull failed")
    docker_backend._executor_config.pull_images = True
    gpu_pool = _install_gpu_pool(docker_backend)

    with pytest.raises(RuntimeError, match="image pull failed"):
        await docker_backend.create_deployment(
            workspace="default",
            name="srv",
            config_name="cfg1",
            labels={"managed-by": MANAGED_BY_LABEL},
            backend_config={},
        )

    gpu_pool.release_gpu.assert_called_once_with("default/srv")


@pytest.mark.asyncio
async def test_create_deployment_releases_gpu_when_container_start_fails(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_entities.get.return_value = _gpu_config()
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    mock_docker_client.containers.run.side_effect = RuntimeError("start failed")
    gpu_pool = _install_gpu_pool(docker_backend)

    update = await docker_backend.create_deployment(
        workspace="default",
        name="srv",
        config_name="cfg1",
        labels={"managed-by": MANAGED_BY_LABEL},
        backend_config={},
    )

    assert update.status == "FAILED"
    gpu_pool.release_gpu.assert_called_once_with("default/srv")


@pytest.mark.asyncio
async def test_create_deployment_maps_command_to_entrypoint(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    """A spec's ``command`` overrides the image ENTRYPOINT; ``args`` is the CMD.

    This mirrors Kubernetes semantics and is required so a driven container
    (e.g. a packaged agent that bakes its own ``ENTRYPOINT``) runs the
    platform-supplied command instead of the image default.
    """
    mock_entities.get.return_value = sample_config()  # command=["echo"], args=["hello"]
    mock_docker_client.containers.get.side_effect = NotFound("missing")
    mock_docker_client.containers.run.return_value = MagicMock(id="abc123")

    await docker_backend.create_deployment(
        workspace="default",
        name="srv",
        config_name="cfg1",
        labels={"managed-by": MANAGED_BY_LABEL},
        backend_config={},
    )

    _, run_kwargs = mock_docker_client.containers.run.call_args
    assert run_kwargs["entrypoint"] == ["echo"]
    assert run_kwargs["command"] == ["hello"]


@pytest.mark.asyncio
async def test_read_status_ready_when_running_without_probe(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    container = MagicMock()
    container.id = "abc123def456"
    container.status = "running"
    container.labels = {
        "managed-by": MANAGED_BY_LABEL,
        RESTART_POLICY_LABEL: "Always",
        CONFIG_NAME_LABEL: "cfg1",
    }
    container.ports = {}
    container.attrs = container_attrs()
    mock_docker_client.containers.get.return_value = container
    mock_entities.get.return_value = sample_config()

    update = await docker_backend.read_status(workspace="default", name="srv")

    assert update.status == "READY"


@pytest.mark.asyncio
async def test_read_status_lost_when_missing_always(
    docker_backend: DockerDeploymentBackend,
    mock_entities: AsyncMock,
    mock_docker_client: MagicMock,
) -> None:
    mock_docker_client.containers.get.side_effect = NotFound("missing")

    deployment_entity = MagicMock()
    deployment_entity.deployment_config = "cfg1"

    async def get_side_effect(entity_type, name, workspace=None):
        if entity_type is Deployment:
            return deployment_entity
        return sample_config(restart_policy="Always")

    mock_entities.get.side_effect = get_side_effect

    update = await docker_backend.read_status(workspace="default", name="srv")

    assert update.status == "LOST"


@pytest.mark.asyncio
async def test_read_status_unknown_on_transient_docker_error(
    docker_backend: DockerDeploymentBackend,
    mock_docker_client: MagicMock,
) -> None:
    mock_docker_client.containers.get.side_effect = APIError("connection reset")

    update = await docker_backend.read_status(workspace="default", name="srv")

    assert update.status == "UNKNOWN"
    assert "Docker API error" in update.status_message


@pytest.mark.asyncio
async def test_delete_deployment_idempotent(
    docker_backend: DockerDeploymentBackend,
    mock_docker_client: MagicMock,
) -> None:
    mock_docker_client.containers.get.side_effect = NotFound("missing")

    update = await docker_backend.delete_deployment("default", "srv")

    assert update.status == "SUCCEEDED"


@pytest.mark.asyncio
async def test_list_managed_deployment_names(
    docker_backend: DockerDeploymentBackend,
    mock_docker_client: MagicMock,
) -> None:
    container = MagicMock()
    container.labels = {
        "managed-by": MANAGED_BY_LABEL,
        DEPLOYMENT_WORKSPACE_LABEL: "default",
        DEPLOYMENT_NAME_LABEL: "srv",
    }
    mock_docker_client.containers.list.return_value = [container]

    names = await docker_backend.list_managed_deployment_names()

    assert names == ["default/srv"]


@pytest.mark.asyncio
async def test_create_volume_bound(
    docker_backend: DockerDeploymentBackend,
    mock_docker_client: MagicMock,
) -> None:
    volume = MagicMock()
    volume.name = "dep-vol-default-data"
    mock_docker_client.volumes.get.side_effect = NotFound("missing")
    mock_docker_client.volumes.create.return_value = volume

    update = await docker_backend.create_volume(
        workspace="default",
        name="data",
        size="1Gi",
        access_modes=["ReadWriteOnce"],
        backend_config={},
    )

    assert update.status == "BOUND"
