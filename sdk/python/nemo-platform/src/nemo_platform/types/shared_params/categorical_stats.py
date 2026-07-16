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

from ..._types import SequenceNotStr

__all__ = ["CategoricalStats"]


class CategoricalStats(TypedDict, total=False):
    """Cardinality signals for string / int columns.

    ``distinct_count`` is always safe to store; the values themselves ARE row data, so they appear
    only when proven to be a small enumeration by an exhaustive scan — the same
    assert-only-what-was-proven rule applied everywhere the profiler would otherwise leak row content.
    """

    distinct_count: Required[int]
    """
    Distinct values among scanned rows: ~=rows_scanned -> id-like; a small bounded
    set corroborates score / category roles.
    """

    values: SequenceNotStr[str]
    """
    The proven enumeration; only when the scan was exhaustive and distinct_count
    <= 32.
    """
