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

__all__ = ["Verifiability"]


class Verifiability(TypedDict, total=False):
    """A found verification target.

    Present only when one exists; absence *is* the claim (not verifiable).
    """

    method: Required[str]
    """extractable_final_answer | ground_truth_column | constraint | test_cases"""

    coverage: float
    """Fraction of sampled rows with a usable verification target."""

    evidence: Iterable[Evidence]
