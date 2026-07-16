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

from typing import Dict, Iterable
from typing_extensions import Required, TypedDict

from .split_profile import SplitProfile
from .column_stats_param import ColumnStatsParam
from .partition_classification_param import PartitionClassificationParam

__all__ = ["PartitionProfileParam"]


class PartitionProfileParam(TypedDict, total=False):
    """
    A file-group sharing one row schema, one top-level directory, and one split-name variant
    (roughly an HF config); named after the directory / variant, else "default".

    File membership and row counts live on ``splits`` — every file lands in exactly one split, so
    partition-level files / num_examples would be derivable duplication.
    """

    classification: Required[PartitionClassificationParam]
    """
    What the data _is_, described objectively — the stored basis a downstream reader
    uses to decide which tasks the dataset can train.

    Holds the partition-level findings only: column-level semantics are the
    `semantic_role` markers on the feature nodes they describe, but the evidence for
    _why_ they were assigned is recorded here.
    """

    features: Required[Iterable["FeatureSchemaParam"]]
    """
    The row schema: measured layout plus inferred role markers, derived de novo
    (nested).
    """

    file_format: Required[str]
    """jsonl | parquet | csv | arrow"""

    splits: Required[Iterable[SplitProfile]]
    """card-declared > path-inferred > single 'default' split."""

    name: str

    stats: Dict[str, ColumnStatsParam]
    """
    Top-level column name -> measurements; sparse (a column with nothing worth
    measuring is omitted); keys are a subset of the top-level `features` names.
    """


from .feature_schema_param import FeatureSchemaParam
