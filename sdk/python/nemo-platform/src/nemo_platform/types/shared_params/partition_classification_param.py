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

from .evidence import Evidence
from .verifiability import Verifiability

__all__ = ["PartitionClassificationParam"]


class PartitionClassificationParam(TypedDict, total=False):
    """
    What the data *is*, described objectively — the stored basis a downstream reader uses to decide
    which tasks the dataset can train.

    Holds the partition-level findings only: column-level semantics are the ``semantic_role`` markers
    on the feature nodes they describe, but the evidence for *why* they were assigned is recorded here.
    """

    dataset_type: Required[str]
    """Dataset-type vocabulary (prompt_completion, preference_pair, ...)."""

    evidence: Iterable[Evidence]
    """
    Why the type / roles / axes were assigned: one flat list, detail strings
    self-describe what they support. A profile-time snapshot; unrecoverable once the
    data or profiler version move.
    """

    format: str
    """standard | conversational | mixed"""

    modality: str
    """text | image_text | audio_text | ..."""

    prompt_form: str
    """explicit | implicit | n/a"""

    verifiability: Verifiability
    """A found verification target.

    Present only when one exists; absence _is_ the claim (not verifiable).
    """
