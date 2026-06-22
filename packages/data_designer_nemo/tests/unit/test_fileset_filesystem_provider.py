# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

from unittest.mock import Mock, patch

import pytest
from data_designer.engine.resources.seed_reader import SeedReaderConfigError
from data_designer_nemo.fileset_filesystem_provider import FilesetFileSystemProvider


def test_create_context_roots_reader_in_canonical_fileset_ref() -> None:
    sdk = Mock()

    with patch("data_designer_nemo.fileset_filesystem_provider.FilesetFileSystem") as fs_class:
        fs_class.return_value.async_impl = True
        fs_class.return_value.asynchronous = False
        context = FilesetFileSystemProvider(sdk, workspace="default").create_context(runtime_path="docs#corpus")

    fs_class.assert_called_once_with(sdk)
    assert str(context.root_path) == "default/docs#corpus"


def test_ensure_root_exists_skips_validated_roots() -> None:
    sdk = Mock()

    with patch("data_designer_nemo.fileset_filesystem_provider.FilesetFileSystem") as fs_class:
        FilesetFileSystemProvider(
            sdk,
            workspace="default",
            validated_roots={"default/docs#corpus"},
        ).ensure_root_exists(runtime_path="docs#corpus")

    fs_class.assert_not_called()


def test_ensure_root_exists_reports_missing_fileset_path() -> None:
    sdk = Mock()

    with patch("data_designer_nemo.fileset_filesystem_provider.FilesetFileSystem") as fs_class:
        fs_class.return_value.exists.side_effect = [False, True]
        provider = FilesetFileSystemProvider(sdk, workspace="default")

        with pytest.raises(SeedReaderConfigError, match="Path 'corpus' not found in fileset 'default/docs'"):
            provider.ensure_root_exists(runtime_path="docs#corpus")

    assert fs_class.return_value.exists.call_count == 2
