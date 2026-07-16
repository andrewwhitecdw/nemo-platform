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

__all__ = ["FileRecord"]


class FileRecord(TypedDict, total=False):
    """One physical file, measured.

    Stores the exact digest inputs (so a profile self-describes its ``content_digest`` and per-file
    staleness is computable) plus what the reader learned cheaply.
    """

    path: Required[str]
    """Relative path within the fileset."""

    size_bytes: Required[int]

    checksum: str
    """As the Files service reports it (e.g.

    "sha256:..."). None falls back to a (path, size) digest, which cannot detect a
    same-size in-place edit.
    """

    num_rows: int
    """Exact only (parquet footer / exhaustive scan), else None."""
