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

from typing import Dict, Union, Iterable
from datetime import datetime
from typing_extensions import Required, Annotated, TypedDict

from ..._utils import PropertyInfo
from .sampling_info import SamplingInfo

__all__ = ["DatasetProfileParam"]


class DatasetProfileParam(TypedDict, total=False):
    """The machine-owned dataset profile — the root of the stored contract."""

    content_digest: Required[str]
    """Digest over the stored FileRecords; staleness = mismatch."""

    created_at: Required[Annotated[Union[str, datetime], PropertyInfo(format="iso8601")]]

    partitions: Required[Iterable["PartitionProfileParam"]]
    """
    Single partition in the common homogeneous case; there is no fileset-level
    rollup.
    """

    sampling: Required[SamplingInfo]
    """How much of the data the profile is based on.

    Consumers read `exhaustive` to decide whether stats are proven facts or
    estimates (e.g. only an exhaustive profile can assert enum / required in a
    bridged JSON Schema, or that verifiability coverage is truly 1.0).
    """

    profile_schema_version: str
    """Semver of THIS contract (e.g. "1.0") — gates consumer compatibility."""

    profiler_info: Dict[str, object]
    """Free-form profiler metadata (name, version, git sha, timings)."""


from .partition_profile_param import PartitionProfileParam
