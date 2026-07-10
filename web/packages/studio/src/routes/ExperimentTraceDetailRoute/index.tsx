// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import {
  useGetExperiment,
  useGetExperimentGroup,
  useGetTrace,
  useListExperiments,
} from '@nemo/sdk/generated/platform/api';
import { ROUTE_PARAMS } from '@studio/constants/routes';
import { useWorkspaceFromPath } from '@studio/hooks/useWorkspaceFromPath';
import { type BreadcrumbsItemProps } from '@studio/providers/breadcrumbs/useBreadcrumbs';
import { QUERY_PARAMETERS } from '@studio/routes/constants';
import { CompareExperimentSelect } from '@studio/routes/ExperimentTraceDetailRoute/CompareExperimentSelect';
import { ExperimentTraceCompare } from '@studio/routes/ExperimentTraceDetailRoute/ExperimentTraceCompare';
import { IntakeTraceDetailContent } from '@studio/routes/IntakeTraceDetailRoute';
import {
  getExperimentDetailRoute,
  getExperimentGroupDetailRoute,
  getExperimentRoute,
  getExperimentTraceCompareRoute,
  getExperimentTraceDetailRoute,
} from '@studio/routes/utils';
import { useRequiredPathParams } from '@studio/util/hooks/useRequiredPathParams';
import { type FC, useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';

export const ExperimentTraceDetailRoute: FC = () => {
  const workspace = useWorkspaceFromPath();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const compareWith = searchParams.get(QUERY_PARAMETERS.compareWith);

  const { traceId, experimentGroupName, experimentName } = useRequiredPathParams([
    ROUTE_PARAMS.traceId,
    ROUTE_PARAMS.experimentGroupName,
    ROUTE_PARAMS.experimentName,
  ]);

  // Fetch primary experiment to get dataset_name for filtering sibling experiments.
  const { data: primaryExperiment } = useGetExperiment(workspace, experimentName);

  // Fetch the experiment group to get its id for the sibling experiment query.
  const { data: group } = useGetExperimentGroup(workspace, experimentGroupName);

  // List all experiments in the same group so the compare selector is populated.
  const { data: siblingsPage, isLoading: isLoadingSiblings } = useListExperiments(
    workspace,
    {
      filter: { experiment_group_id: group?.id },
      page_size: 1000,
    },
    { query: { enabled: Boolean(group?.id) } }
  );

  // Filter to experiments sharing the same dataset as the primary.
  const comparableExperiments = useMemo(() => {
    if (!siblingsPage?.data || !primaryExperiment?.dataset_name) return [];
    return siblingsPage.data.filter((e) => e.dataset_name === primaryExperiment.dataset_name);
  }, [siblingsPage, primaryExperiment]);

  // Fetch the primary trace to extract test_case_id (needed to look up the compare session).
  const { data: primaryTrace, isLoading: isPrimaryTraceLoading } = useGetTrace(workspace, traceId, {
    mode: 'summary',
  });
  const testCaseId = primaryTrace?.experiment_context?.test_case_id;

  const parentBreadcrumbs = useMemo<BreadcrumbsItemProps[]>(
    () => [
      { slotLabel: 'Experiment Groups', href: getExperimentRoute(workspace) },
      {
        slotLabel: experimentGroupName,
        href: getExperimentGroupDetailRoute(workspace, experimentGroupName),
      },
      {
        slotLabel: experimentName,
        href: getExperimentDetailRoute(workspace, experimentGroupName, experimentName),
      },
    ],
    [workspace, experimentGroupName, experimentName]
  );

  const handleCompareChange = (selectedExperimentName: string) => {
    navigate(
      getExperimentTraceCompareRoute(
        workspace,
        experimentGroupName,
        experimentName,
        traceId,
        selectedExperimentName
      )
    );
  };

  const handleClearCompare = () => {
    navigate(
      getExperimentTraceDetailRoute(workspace, experimentGroupName, experimentName, traceId)
    );
  };

  const compareSelector = (
    <div className="flex items-center gap-density-md px-density-2xl pb-density-md">
      <CompareExperimentSelect
        experiments={comparableExperiments}
        currentExperimentName={experimentName}
        value={compareWith}
        onChange={handleCompareChange}
        isLoading={isLoadingSiblings}
      />
      {compareWith && (
        <button className="text-sm text-content-link hover:underline" onClick={handleClearCompare}>
          Clear
        </button>
      )}
    </div>
  );

  if (compareWith) {
    return (
      <div className="flex h-full flex-col">
        {compareSelector}
        <ExperimentTraceCompare
          workspace={workspace}
          experimentGroupName={experimentGroupName}
          primaryExperimentName={experimentName}
          primaryTraceId={traceId}
          compareExperimentName={compareWith}
          testCaseId={testCaseId}
          isPrimaryTraceLoading={isPrimaryTraceLoading}
        />
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      {compareSelector}
      <div className="min-h-0 flex-1 overflow-auto">
        <IntakeTraceDetailContent traceId={traceId} parentBreadcrumbs={parentBreadcrumbs} />
      </div>
    </div>
  );
};
