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

import httpx

from ..._types import Body, Query, Headers, NotGiven, not_given
from ..._utils import path_template
from ..._compat import cached_property
from ..._resource import SyncAPIResource, AsyncAPIResource
from ..._response import (
    to_raw_response_wrapper,
    to_streamed_response_wrapper,
    async_to_raw_response_wrapper,
    async_to_streamed_response_wrapper,
)
from ..._base_client import make_request_options
from ...types.filesets.fileset_profile_response import FilesetProfileResponse
from ...types.filesets.submit_profile_job_response import SubmitProfileJobResponse

__all__ = ["FilesetsResource", "AsyncFilesetsResource"]


class FilesetsResource(SyncAPIResource):
    @cached_property
    def with_raw_response(self) -> FilesetsResourceWithRawResponse:
        """
        This property can be used as a prefix for any HTTP method call to return
        the raw response object instead of the parsed content.

        For more information, see https://docs.nvidia.com/nemo/microservices/latest/pysdk/index.html#accessing-raw-response-data-e-g-headers
        """
        return FilesetsResourceWithRawResponse(self)

    @cached_property
    def with_streaming_response(self) -> FilesetsResourceWithStreamingResponse:
        """
        An alternative to `.with_raw_response` that doesn't eagerly read the response body.

        For more information, see https://docs.nvidia.com/nemo/microservices/latest/pysdk/index.html#with_streaming_response
        """
        return FilesetsResourceWithStreamingResponse(self)

    def get_profile(
        self,
        name: str,
        *,
        workspace: str | None = None,
        # Use the following arguments if you need to pass additional parameters to the API that aren't available via kwargs.
        # The extra values given here take precedence over values defined on the client or passed to this method.
        extra_headers: Headers | None = None,
        extra_query: Query | None = None,
        extra_body: Body | None = None,
        timeout: float | httpx.Timeout | None | NotGiven = not_given,
    ) -> FilesetProfileResponse:
        """
        Get the stored dataset profile for a fileset, with the current profiling state.

        `state` is `ready` (a profile is available), `running` (a job is in flight),
        `failed` (the last job errored or was cancelled and no profile exists), or
        `absent` (never profiled). A stored profile short-circuits to `ready` without
        querying the Jobs service, so a re-profile running over an existing profile
        still reads `ready` (with the current profile) and GET stays resilient to a
        Jobs-service outage.

        Args:
          extra_headers: Send extra headers

          extra_query: Add additional query parameters to the request

          extra_body: Add additional JSON properties to the request

          timeout: Override the client-level default timeout for this request, in seconds
        """
        if workspace is None:
            workspace = self._client._get_workspace_path_param()
        if not workspace:
            raise ValueError(f"Expected a non-empty value for `workspace` but received {workspace!r}")
        if not name:
            raise ValueError(f"Expected a non-empty value for `name` but received {name!r}")
        return self._get(
            path_template(
                "/apis/files/v2/workspaces/{workspace}/filesets/{name}/profile", workspace=workspace, name=name
            ),
            options=make_request_options(
                extra_headers=extra_headers, extra_query=extra_query, extra_body=extra_body, timeout=timeout
            ),
            cast_to=FilesetProfileResponse,
        )

    def profile(
        self,
        name: str,
        *,
        workspace: str | None = None,
        # Use the following arguments if you need to pass additional parameters to the API that aren't available via kwargs.
        # The extra values given here take precedence over values defined on the client or passed to this method.
        extra_headers: Headers | None = None,
        extra_query: Query | None = None,
        extra_body: Body | None = None,
        timeout: float | httpx.Timeout | None | NotGiven = not_given,
    ) -> SubmitProfileJobResponse:
        """
        Profile a fileset's dataset contents.

        Submits a background job that runs the dataset profiler over the fileset,
        persists the resulting profile onto the fileset (read it via
        `GET .../filesets/{name}/profile`), and publishes it as a job result artifact.
        If a profiling job for this fileset is already running, that job is returned
        instead of submitting a duplicate.

        Args:
          extra_headers: Send extra headers

          extra_query: Add additional query parameters to the request

          extra_body: Add additional JSON properties to the request

          timeout: Override the client-level default timeout for this request, in seconds
        """
        if workspace is None:
            workspace = self._client._get_workspace_path_param()
        if not workspace:
            raise ValueError(f"Expected a non-empty value for `workspace` but received {workspace!r}")
        if not name:
            raise ValueError(f"Expected a non-empty value for `name` but received {name!r}")
        return self._post(
            path_template(
                "/apis/files/v2/workspaces/{workspace}/filesets/{name}/profile", workspace=workspace, name=name
            ),
            options=make_request_options(
                extra_headers=extra_headers, extra_query=extra_query, extra_body=extra_body, timeout=timeout
            ),
            cast_to=SubmitProfileJobResponse,
        )


class AsyncFilesetsResource(AsyncAPIResource):
    @cached_property
    def with_raw_response(self) -> AsyncFilesetsResourceWithRawResponse:
        """
        This property can be used as a prefix for any HTTP method call to return
        the raw response object instead of the parsed content.

        For more information, see https://docs.nvidia.com/nemo/microservices/latest/pysdk/index.html#accessing-raw-response-data-e-g-headers
        """
        return AsyncFilesetsResourceWithRawResponse(self)

    @cached_property
    def with_streaming_response(self) -> AsyncFilesetsResourceWithStreamingResponse:
        """
        An alternative to `.with_raw_response` that doesn't eagerly read the response body.

        For more information, see https://docs.nvidia.com/nemo/microservices/latest/pysdk/index.html#with_streaming_response
        """
        return AsyncFilesetsResourceWithStreamingResponse(self)

    async def get_profile(
        self,
        name: str,
        *,
        workspace: str | None = None,
        # Use the following arguments if you need to pass additional parameters to the API that aren't available via kwargs.
        # The extra values given here take precedence over values defined on the client or passed to this method.
        extra_headers: Headers | None = None,
        extra_query: Query | None = None,
        extra_body: Body | None = None,
        timeout: float | httpx.Timeout | None | NotGiven = not_given,
    ) -> FilesetProfileResponse:
        """
        Get the stored dataset profile for a fileset, with the current profiling state.

        `state` is `ready` (a profile is available), `running` (a job is in flight),
        `failed` (the last job errored or was cancelled and no profile exists), or
        `absent` (never profiled). A stored profile short-circuits to `ready` without
        querying the Jobs service, so a re-profile running over an existing profile
        still reads `ready` (with the current profile) and GET stays resilient to a
        Jobs-service outage.

        Args:
          extra_headers: Send extra headers

          extra_query: Add additional query parameters to the request

          extra_body: Add additional JSON properties to the request

          timeout: Override the client-level default timeout for this request, in seconds
        """
        if workspace is None:
            workspace = self._client._get_workspace_path_param()
        if not workspace:
            raise ValueError(f"Expected a non-empty value for `workspace` but received {workspace!r}")
        if not name:
            raise ValueError(f"Expected a non-empty value for `name` but received {name!r}")
        return await self._get(
            path_template(
                "/apis/files/v2/workspaces/{workspace}/filesets/{name}/profile", workspace=workspace, name=name
            ),
            options=make_request_options(
                extra_headers=extra_headers, extra_query=extra_query, extra_body=extra_body, timeout=timeout
            ),
            cast_to=FilesetProfileResponse,
        )

    async def profile(
        self,
        name: str,
        *,
        workspace: str | None = None,
        # Use the following arguments if you need to pass additional parameters to the API that aren't available via kwargs.
        # The extra values given here take precedence over values defined on the client or passed to this method.
        extra_headers: Headers | None = None,
        extra_query: Query | None = None,
        extra_body: Body | None = None,
        timeout: float | httpx.Timeout | None | NotGiven = not_given,
    ) -> SubmitProfileJobResponse:
        """
        Profile a fileset's dataset contents.

        Submits a background job that runs the dataset profiler over the fileset,
        persists the resulting profile onto the fileset (read it via
        `GET .../filesets/{name}/profile`), and publishes it as a job result artifact.
        If a profiling job for this fileset is already running, that job is returned
        instead of submitting a duplicate.

        Args:
          extra_headers: Send extra headers

          extra_query: Add additional query parameters to the request

          extra_body: Add additional JSON properties to the request

          timeout: Override the client-level default timeout for this request, in seconds
        """
        if workspace is None:
            workspace = self._client._get_workspace_path_param()
        if not workspace:
            raise ValueError(f"Expected a non-empty value for `workspace` but received {workspace!r}")
        if not name:
            raise ValueError(f"Expected a non-empty value for `name` but received {name!r}")
        return await self._post(
            path_template(
                "/apis/files/v2/workspaces/{workspace}/filesets/{name}/profile", workspace=workspace, name=name
            ),
            options=make_request_options(
                extra_headers=extra_headers, extra_query=extra_query, extra_body=extra_body, timeout=timeout
            ),
            cast_to=SubmitProfileJobResponse,
        )


class FilesetsResourceWithRawResponse:
    def __init__(self, filesets: FilesetsResource) -> None:
        self._filesets = filesets

        self.get_profile = to_raw_response_wrapper(
            filesets.get_profile,
        )
        self.profile = to_raw_response_wrapper(
            filesets.profile,
        )


class AsyncFilesetsResourceWithRawResponse:
    def __init__(self, filesets: AsyncFilesetsResource) -> None:
        self._filesets = filesets

        self.get_profile = async_to_raw_response_wrapper(
            filesets.get_profile,
        )
        self.profile = async_to_raw_response_wrapper(
            filesets.profile,
        )


class FilesetsResourceWithStreamingResponse:
    def __init__(self, filesets: FilesetsResource) -> None:
        self._filesets = filesets

        self.get_profile = to_streamed_response_wrapper(
            filesets.get_profile,
        )
        self.profile = to_streamed_response_wrapper(
            filesets.profile,
        )


class AsyncFilesetsResourceWithStreamingResponse:
    def __init__(self, filesets: AsyncFilesetsResource) -> None:
        self._filesets = filesets

        self.get_profile = async_to_streamed_response_wrapper(
            filesets.get_profile,
        )
        self.profile = async_to_streamed_response_wrapper(
            filesets.profile,
        )
