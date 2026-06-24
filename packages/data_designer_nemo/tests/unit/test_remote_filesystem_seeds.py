# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import data_designer.config as dd
import pytest
from data_designer.engine.resources.seed_reader import DirectorySeedReader, FileContentsSeedReader
from data_designer_nemo.context import RemoteDataDesignerContext
from data_designer_nemo.errors import NDDInvalidConfigError
from data_designer_nemo.fileset_file_seed_source import FilesetFileSeedSource
from data_designer_nemo.seed import _validate_seed_from_files_service, validate_seed
from nemo_platform import AsyncNeMoPlatform


def test_remote_context_includes_filesystem_seed_readers() -> None:
    readers = RemoteDataDesignerContext(Mock(), "default").get_seed_readers()

    assert any(isinstance(reader, DirectorySeedReader) for reader in readers)
    assert any(isinstance(reader, FileContentsSeedReader) for reader in readers)


@pytest.mark.asyncio
async def test_validate_seed_returns_canonical_validated_filesystem_root() -> None:
    sdk = AsyncMock(spec=AsyncNeMoPlatform)
    sdk.files.filesets.retrieve = AsyncMock()
    sdk.files.list = AsyncMock(return_value=Mock(data=[Mock(path="corpus/a.md")]))

    builder = dd.DataDesignerConfigBuilder()
    builder.with_seed_dataset(dd.FileContentsSeedSource(path="docs#corpus", file_pattern="*.md"))
    config = builder.build()

    validated_root = await validate_seed(config, "default", sdk, is_local=False)

    assert validated_root == "default/docs#corpus"
    sdk.files.filesets.retrieve.assert_awaited_once_with(name="docs", workspace="default")
    sdk.files.list.assert_awaited_once_with(remote_path="corpus", fileset="docs", workspace="default")


@pytest.mark.asyncio
async def test_validate_seed_rejects_path_with_no_files() -> None:
    sdk = AsyncMock(spec=AsyncNeMoPlatform)
    sdk.files.filesets.retrieve = AsyncMock()
    sdk.files.list = AsyncMock(return_value=Mock(data=[]))

    builder = dd.DataDesignerConfigBuilder()
    builder.with_seed_dataset(dd.FileContentsSeedSource(path="docs#corpus", file_pattern="*.md"))
    config = builder.build()

    with pytest.raises(NDDInvalidConfigError, match="contains no files to use as seed data"):
        await validate_seed(config, "default", sdk, is_local=False)


@pytest.mark.asyncio
async def test_validate_seed_reports_missing_fileset_file() -> None:
    # FilesetFileSeedSource points at a single file, so the error should say "File ... not found"
    # rather than the directory-style "contains no files" message.
    sdk = AsyncMock(spec=AsyncNeMoPlatform)
    sdk.files.filesets.retrieve = AsyncMock()
    sdk.files.list = AsyncMock(return_value=Mock(data=[]))

    seed_source = FilesetFileSeedSource(path="docs#corpus/missing.parquet")

    with pytest.raises(NDDInvalidConfigError, match=r"File 'corpus/missing.parquet' not found"):
        await _validate_seed_from_files_service(seed_source, "default", sdk)
