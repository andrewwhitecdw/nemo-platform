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

from typing import Optional

from ..._models import BaseModel
from .text_stats import TextStats
from .text_quality import TextQuality
from .message_stats import MessageStats
from .numeric_stats import NumericStats
from .categorical_stats import CategoricalStats

__all__ = ["ColumnStatsParam"]


class ColumnStatsParam(BaseModel):
    """
    Measurements for one top-level column (keyed by name in ``PartitionProfile.stats``).

    The kind-specific block is populated by dtype; deep measurements fold into it (e.g.
    ``MessageStats.content_chars``) so stats stay flat — no path addressing to drift against the
    schema tree. Never row values — profiles stay safe to display / export without leaking data —
    with one gated exception: ``categorical.values``, a proven small enumeration.
    """

    categorical: Optional[CategoricalStats] = None
    """Cardinality signals for string / int columns.

    `distinct_count` is always safe to store; the values themselves ARE row data, so
    they appear only when proven to be a small enumeration by an exhaustive scan —
    the same assert-only-what-was-proven rule applied everywhere the profiler would
    otherwise leak row content.
    """

    messages: Optional[MessageStats] = None
    """Measurements for a `messages` column (a list of `{role, content}`)."""

    null_rate: Optional[float] = None

    numeric: Optional[NumericStats] = None
    """Measurements for a numeric column."""

    quality: Optional[TextQuality] = None
    """Cheap, single-pass corruption signals for a text column.

    Flags training-wrecking data, not toxicity / PII.
    """

    text: Optional[TextStats] = None
    """Measurements for a `string` column."""
