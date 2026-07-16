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

__all__ = ["TextQuality"]


class TextQuality(TypedDict, total=False):
    """Cheap, single-pass corruption signals for a text column.

    Flags training-wrecking data, not
    toxicity / PII.
    """

    non_ascii_ratio: Required[float]
    """Encoding / non-Latin signal."""

    repetition_score: Required[float]
    """Degenerate repeated-substring loops."""

    whitespace_ratio: Required[float]
    """Padding / bad scraping."""
