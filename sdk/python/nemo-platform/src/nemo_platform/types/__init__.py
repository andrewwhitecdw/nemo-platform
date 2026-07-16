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

from . import shared
from .. import _compat
from .shared import (
    Evidence as Evidence,
    ModelSpec as ModelSpec,
    MoEConfig as MoEConfig,
    Quantiles as Quantiles,
    TextStats as TextStats,
    FileRecord as FileRecord,
    PromptData as PromptData,
    AuthContext as AuthContext,
    ColumnStats as ColumnStats,
    MambaConfig as MambaConfig,
    TextQuality as TextQuality,
    MessageStats as MessageStats,
    NumericStats as NumericStats,
    SamplingInfo as SamplingInfo,
    SplitProfile as SplitProfile,
    StringFilter as StringFilter,
    BackendFormat as BackendFormat,
    FeatureSchema as FeatureSchema,
    Verifiability as Verifiability,
    DatasetProfile as DatasetProfile,
    DatetimeFilter as DatetimeFilter,
    DeleteResponse as DeleteResponse,
    FinetuningType as FinetuningType,
    PaginationData as PaginationData,
    PlatformJobLog as PlatformJobLog,
    ToolCallConfig as ToolCallConfig,
    APIEndpointData as APIEndpointData,
    FilesetMetadata as FilesetMetadata,
    FileStorageType as FileStorageType,
    InferenceParams as InferenceParams,
    LinearLayerSpec as LinearLayerSpec,
    ValidationError as ValidationError,
    CategoricalStats as CategoricalStats,
    ColumnStatsParam as ColumnStatsParam,
    GenericSortField as GenericSortField,
    PartitionProfile as PartitionProfile,
    PlatformJobStatus as PlatformJobStatus,
    FeatureSchemaParam as FeatureSchemaParam,
    PlatformJobLogPage as PlatformJobLogPage,
    DatasetProfileParam as DatasetProfileParam,
    HTTPValidationError as HTTPValidationError,
    SlidingWindowConfig as SlidingWindowConfig,
    FilesetMetadataParam as FilesetMetadataParam,
    ModelMetadataContent as ModelMetadataContent,
    AuthDiscoveryResponse as AuthDiscoveryResponse,
    OidcDiscoveryResponse as OidcDiscoveryResponse,
    PartitionProfileParam as PartitionProfileParam,
    DatasetMetadataContent as DatasetMetadataContent,
    PartitionClassification as PartitionClassification,
    PlatformJobResultResponse as PlatformJobResultResponse,
    PlatformJobStatusResponse as PlatformJobStatusResponse,
    ToolCallingMetadataContent as ToolCallingMetadataContent,
    DatasetMetadataContentParam as DatasetMetadataContentParam,
    PartitionClassificationParam as PartitionClassificationParam,
    PlatformJobListResultResponse as PlatformJobListResultResponse,
    PlatformJobStepStatusResponse as PlatformJobStepStatusResponse,
    PlatformJobTaskStatusResponse as PlatformJobTaskStatusResponse,
)

# Rebuild cyclical models only after all modules are imported.
# This ensures that, when building the deferred (due to cyclical references) model schema,
# Pydantic can resolve the necessary references.
# See: https://github.com/pydantic/pydantic/issues/11250 for more context.
if _compat.PYDANTIC_V1:
    shared.dataset_metadata_content.DatasetMetadataContent.update_forward_refs()  # type: ignore
    shared.dataset_metadata_content_param.DatasetMetadataContentParam.update_forward_refs()  # type: ignore
    shared.dataset_profile.DatasetProfile.update_forward_refs()  # type: ignore
    shared.dataset_profile_param.DatasetProfileParam.update_forward_refs()  # type: ignore
    shared.feature_schema.FeatureSchema.update_forward_refs()  # type: ignore
    shared.feature_schema_param.FeatureSchemaParam.update_forward_refs()  # type: ignore
    shared.fileset_metadata.FilesetMetadata.update_forward_refs()  # type: ignore
    shared.fileset_metadata_param.FilesetMetadataParam.update_forward_refs()  # type: ignore
    shared.partition_profile.PartitionProfile.update_forward_refs()  # type: ignore
    shared.partition_profile_param.PartitionProfileParam.update_forward_refs()  # type: ignore
else:
    shared.dataset_metadata_content.DatasetMetadataContent.model_rebuild(_parent_namespace_depth=0)
    shared.dataset_metadata_content_param.DatasetMetadataContentParam.model_rebuild(_parent_namespace_depth=0)
    shared.dataset_profile.DatasetProfile.model_rebuild(_parent_namespace_depth=0)
    shared.dataset_profile_param.DatasetProfileParam.model_rebuild(_parent_namespace_depth=0)
    shared.feature_schema.FeatureSchema.model_rebuild(_parent_namespace_depth=0)
    shared.feature_schema_param.FeatureSchemaParam.model_rebuild(_parent_namespace_depth=0)
    shared.fileset_metadata.FilesetMetadata.model_rebuild(_parent_namespace_depth=0)
    shared.fileset_metadata_param.FilesetMetadataParam.model_rebuild(_parent_namespace_depth=0)
    shared.partition_profile.PartitionProfile.model_rebuild(_parent_namespace_depth=0)
    shared.partition_profile_param.PartitionProfileParam.model_rebuild(_parent_namespace_depth=0)
