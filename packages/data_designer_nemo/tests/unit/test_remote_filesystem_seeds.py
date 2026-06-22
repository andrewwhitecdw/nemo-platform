# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, Mock

import data_designer.config as dd
import pytest
from data_designer.engine.resources.seed_reader import DirectorySeedReader, FileContentsSeedReader
from data_designer_nemo.context import RemoteDataDesignerContext
from data_designer_nemo.seed import validate_seed
from data_designer_nemo.unsupported_features import validate_seed_config_for_execution_context
from nemo_platform import AsyncNeMoPlatform


def _make_config(source: Any) -> dd.DataDesignerConfig:
    builder = dd.DataDesignerConfigBuilder()
    builder.with_seed_dataset(source)
    return builder.build()


def test_remote_seed_type_validation_allows_filesystem_seed_sources() -> None:
    validate_seed_config_for_execution_context(
        _make_config(dd.DirectorySeedSource(path="workspace/docs#corpus")),
        is_local=False,
    )
    validate_seed_config_for_execution_context(
        _make_config(dd.FileContentsSeedSource(path="workspace/docs#corpus")),
        is_local=False,
    )


def test_remote_context_includes_filesystem_seed_readers() -> None:
    readers = RemoteDataDesignerContext(Mock(), "default").get_seed_readers()

    assert any(isinstance(reader, DirectorySeedReader) for reader in readers)
    assert any(isinstance(reader, FileContentsSeedReader) for reader in readers)


@pytest.mark.asyncio
async def test_validate_seed_returns_canonical_validated_filesystem_root() -> None:
    sdk = AsyncMock(spec=AsyncNeMoPlatform)
    sdk.files.filesets.retrieve = AsyncMock()
    sdk.files.list = AsyncMock(return_value=Mock(data=[Mock(path="corpus/a.md")]))
    config = _make_config(dd.FileContentsSeedSource(path="docs#corpus", file_pattern="*.md"))

    validated_root = await validate_seed(config, "default", sdk)

    assert validated_root == "default/docs#corpus"
    sdk.files.filesets.retrieve.assert_awaited_once_with(name="docs", workspace="default")
    sdk.files.list.assert_awaited_once_with(remote_path="corpus", fileset="docs", workspace="default")
