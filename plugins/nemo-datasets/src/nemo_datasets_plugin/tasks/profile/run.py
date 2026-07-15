# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Dataset-profiler task.

Runs inside the ``nmp-cpu-tasks`` container in a real deployment, or directly in
the platform virtualenv via the subprocess job backend for local development. It
reads a ``{"workspace", "fileset"}`` step config, downloads the fileset's files,
runs the dataset profiler over them, and publishes the resulting
``DatasetProfile`` as a job result artifact named ``profile`` (``profile.json``).
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

from nemo_datasets_plugin.profiler.file_source import LocalFileSource
from nemo_datasets_plugin.profiler.pipeline import profile
from nemo_platform import NeMoPlatform
from nemo_platform_plugin.client.adapter import client_from_platform
from nemo_platform_plugin.files.client import FilesClient
from nemo_platform_plugin.files.dataset_profile import DatasetProfile
from nemo_platform_plugin.files.metadata import DatasetMetadataContent, FilesetMetadata
from nemo_platform_plugin.files.types import UpdateFilesetRequest
from nemo_platform_plugin.job_results import PlatformJobResults
from nemo_platform_plugin.jobs.constants import (
    NEMO_JOB_FILESET_ENVVAR,
    NEMO_JOB_ID_ENVVAR,
    NEMO_JOB_STEP_CONFIG_FILE_PATH_ENVVAR,
    NEMO_JOB_WORKSPACE_ENVVAR,
)
from nemo_platform_plugin.jobs.file_manager import FilesetFileManager
from nemo_platform_plugin.sdk_provider import get_platform_sdk

logger = logging.getLogger(__name__)

# The service identity the task authenticates as. Any ``service:*`` principal is
# granted the internal ``ServiceSystem`` role, so no registration is required;
# a dedicated name just keeps audit logs and traces attributable.
_SERVICE_IDENTITY = "datasets"

# Result artifact published back to the job's fileset.
_PROFILE_RESULT_NAME = "profile"
_PROFILE_FILE_NAME = "profile.json"


def run(sdk: NeMoPlatform | None = None) -> int:
    """Entry point for the profiler task. Returns a process exit code."""
    _configure_logging()
    try:
        service_sdk = sdk or get_platform_sdk(as_service=_SERVICE_IDENTITY)
        config = _load_step_config()
        workspace = config.get("workspace") or _required_env(NEMO_JOB_WORKSPACE_ENVVAR)
        fileset = config.get("fileset") or _required_env(NEMO_JOB_FILESET_ENVVAR)
        job_name = _required_env(NEMO_JOB_ID_ENVVAR)
        return _profile_fileset(service_sdk, workspace=workspace, fileset=fileset, job_name=job_name)
    except Exception:
        logger.exception("Dataset profiler task failed")
        return 1


def _profile_fileset(sdk: NeMoPlatform, *, workspace: str, fileset: str, job_name: str) -> int:
    manager = FilesetFileManager(
        workspace=workspace,
        fileset_name=fileset,
        sdk=sdk,
        ensure_fileset_exists=False,
    )
    logger.info("Downloading fileset %s/%s", workspace, fileset)
    downloaded = manager.download_from_url(manager.url())
    try:
        dataset_profile = profile(LocalFileSource(downloaded.path))

        # Persist the profile onto the dataset fileset so it is discoverable via
        # GET .../filesets/{name}/profile, then also publish it as a job artifact.
        _persist_profile_to_fileset(sdk, workspace=workspace, fileset=fileset, dataset_profile=dataset_profile)

        result_dir = Path(tempfile.mkdtemp(prefix="dataset-profile-")) / _PROFILE_RESULT_NAME
        result_dir.mkdir(parents=True)
        (result_dir / _PROFILE_FILE_NAME).write_text(dataset_profile.model_dump_json(indent=2))

        results = PlatformJobResults(job_name=job_name, workspace=workspace, sdk=sdk)
        ref = results.save(_PROFILE_RESULT_NAME, result_dir)
        logger.info("Published dataset profile for %s/%s: %s", workspace, fileset, ref.artifact_url)
        return 0
    finally:
        downloaded.cleanup_tmp_dir()


def _persist_profile_to_fileset(
    sdk: NeMoPlatform,
    *,
    workspace: str,
    fileset: str,
    dataset_profile: DatasetProfile,
) -> None:
    """Write ``dataset_profile`` onto the fileset's dataset metadata, preserving other metadata."""
    files_client = client_from_platform(sdk, FilesClient)
    current = files_client.get_fileset(workspace=workspace, name=fileset).data()
    metadata = current.metadata or FilesetMetadata()
    dataset_meta = metadata.dataset or DatasetMetadataContent()
    dataset_meta = dataset_meta.model_copy(update={"profile": dataset_profile})
    metadata = metadata.model_copy(update={"dataset": dataset_meta})
    files_client.update_fileset(workspace=workspace, name=fileset, body=UpdateFilesetRequest(metadata=metadata))
    logger.info("Persisted profile to fileset %s/%s metadata", workspace, fileset)


def _load_step_config() -> dict:
    path = os.environ.get(NEMO_JOB_STEP_CONFIG_FILE_PATH_ENVVAR)
    if not path:
        raise RuntimeError(f"{NEMO_JOB_STEP_CONFIG_FILE_PATH_ENVVAR} not set; running outside the platform?")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required job environment variable: {name}")
    return value


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
