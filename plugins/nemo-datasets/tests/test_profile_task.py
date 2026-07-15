# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for the dataset-profiler job task."""

from pathlib import Path
from types import SimpleNamespace

import nemo_datasets_plugin.tasks.profile.run as run_mod
import pyarrow as pa
import pyarrow.parquet as pq
from nemo_platform_plugin.files.dataset_profile import DatasetProfile
from nemo_platform_plugin.files.metadata import FilesetMetadata
from nemo_platform_plugin.job_results import ResultRef
from nemo_platform_plugin.jobs.constants import NEMO_JOB_STEP_CONFIG_FILE_PATH_ENVVAR
from nemo_platform_plugin.jobs.file_manager import TmpDirPath


def _write_parquet_dataset(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    table = pa.table({"prompt": ["a", "b"], "completion": ["x", "y"]})
    pq.write_table(table, directory / "train.parquet")


def test_profile_fileset_downloads_profiles_and_saves(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    _write_parquet_dataset(data_dir)
    throwaway = tmp_path / "throwaway"
    throwaway.mkdir()

    class FakeManager:
        def __init__(self, **kwargs):
            self.workspace = kwargs["workspace"]
            self.fileset_name = kwargs["fileset_name"]

        def url(self, remote_path=None):
            return f"{self.workspace}/{self.fileset_name}"

        def download_from_url(self, url, local_dir=None):
            return TmpDirPath(path=data_dir, tmp_dir=throwaway)

    saved: dict = {}

    class FakeResults:
        def __init__(self, **kwargs):
            saved["ctor"] = kwargs

        def save(self, name, local_path, ignore_patterns=None):
            saved["name"] = name
            saved["path"] = Path(local_path)
            return ResultRef(name=name, artifact_url="fileset://ws/fs/results/1/profile")

    persisted: dict = {}

    class FakeFilesClient:
        def get_fileset(self, *, workspace, name):
            fileset = SimpleNamespace(metadata=FilesetMetadata(dataset=None))
            return SimpleNamespace(data=lambda: fileset)

        def update_fileset(self, *, workspace, name, body):
            persisted["workspace"] = workspace
            persisted["name"] = name
            persisted["body"] = body

    monkeypatch.setattr(run_mod, "FilesetFileManager", FakeManager)
    monkeypatch.setattr(run_mod, "PlatformJobResults", FakeResults)
    monkeypatch.setattr(run_mod, "client_from_platform", lambda sdk, client_cls: FakeFilesClient())

    rc = run_mod._profile_fileset(object(), workspace="ws", fileset="fs", job_name="job1")

    assert rc == 0
    assert saved["name"] == "profile"
    assert saved["ctor"] == {"job_name": "job1", "workspace": "ws", "sdk": saved["ctor"]["sdk"]}
    profile_json = saved["path"] / "profile.json"
    assert profile_json.is_file()
    profile = DatasetProfile.model_validate_json(profile_json.read_text())
    assert profile.partitions
    # The profile was persisted onto the fileset's dataset metadata.
    assert persisted["name"] == "fs"
    persisted_profile = persisted["body"].metadata.dataset.profile
    assert persisted_profile.partitions[0].classification.dataset_type == "prompt_completion"
    # The throwaway download dir is cleaned up.
    assert not throwaway.exists()


def test_run_returns_1_without_step_config(monkeypatch):
    monkeypatch.delenv(NEMO_JOB_STEP_CONFIG_FILE_PATH_ENVVAR, raising=False)
    monkeypatch.setattr(run_mod, "get_platform_sdk", lambda **kwargs: object())

    assert run_mod.run() == 1
