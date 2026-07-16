# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# File generated from our OpenAPI spec by Stainless. See CONTRIBUTING.md for details.

from __future__ import annotations

from typing import Iterable
from typing_extensions import Required, TypedDict

from .file_record import FileRecord

__all__ = ["SplitProfile"]


class SplitProfile(TypedDict, total=False):
    """A split within a partition.

    Resolution precedence (declared structure beats inference):

    1. HF card front-matter when the fileset ships a README — ``configs[].data_files`` maps splits to
       file globs explicitly;
    2. best-effort inference from file paths (train/test/validation markers, sharded layouts like
       ``data/train-00000-of-00003.parquet``); path markers are matched against canonical names and
       common aliases (val/valid/dev -> validation), the normalized concept lands in ``canonical``, and
       the split keeps its on-disk ``name``;
    3. otherwise leave it alone: a single "default" split holding all files.

    A split encoded as a *data column* (a value inside each row rather than a file grouping) is not
    resolved here; such files profile as a single split.
    """

    files: Required[Iterable[FileRecord]]

    name: Required[str]
    """The on-disk name: train | test | train_prefs | ..."""

    canonical: str
    """Normalized concept: train | validation | test; None when nothing matches.

    E.g. train_prefs -> train, with the variant's intent kept in `name`.
    """

    num_examples: int
    """Exact when exhaustive / from parquet footers, else estimated."""
