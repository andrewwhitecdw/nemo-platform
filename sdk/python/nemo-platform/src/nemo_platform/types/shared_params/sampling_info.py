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

from typing_extensions import Required, TypedDict

__all__ = ["SamplingInfo"]


class SamplingInfo(TypedDict, total=False):
    """How much of the data the profile is based on.

    Consumers read ``exhaustive`` to decide whether stats are proven facts or estimates (e.g. only an
    exhaustive profile can assert enum / required in a bridged JSON Schema, or that verifiability
    coverage is truly 1.0).
    """

    exhaustive: Required[bool]
    """True => every row of every file was parsed."""

    files_scanned: Required[int]
    """
    Every file should be probed (head-sampling a subset of files hides late columns
    / schema drift); < the fileset's file count only when scale forces file-level
    sampling.
    """

    rows_scanned: Required[int]
    """Total rows actually parsed across all files."""

    strategy: Required[str]
    """full | stratified_probes | random.

    Kept explicit alongside `exhaustive` because, with an open strategy vocabulary,
    consumers can't derive exhaustiveness from the strategy name alone.
    """

    per_file_row_cap: int
    """Cap that bounded per-file reads, if any."""

    rows_total: int
    """Exact when cheaply known (parquet footer, exhaustive scan)."""

    seed: int
    """RNG seed used for row selection, for reproducibility."""
