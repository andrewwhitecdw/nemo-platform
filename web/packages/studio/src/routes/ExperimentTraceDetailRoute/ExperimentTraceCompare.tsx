// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { PageHeader, Stack } from '@nvidia/foundations-react-core';
import { AccessibleTitle } from '@studio/components/AccessibleTitle';
import { IntakeTraceDetailView } from '@studio/components/IntakeDetail/TraceDetailView';
import { Loading } from '@studio/components/Layouts/Loading';
import {
  type BreadcrumbsItemProps,
  useBreadcrumbs,
} from '@studio/providers/breadcrumbs/useBreadcrumbs';
import { useCompareSession } from '@studio/routes/ExperimentTraceDetailRoute/useCompareSession';
import { getExperimentGroupDetailRoute, getExperimentRoute } from '@studio/routes/utils';
import { ExperimentDetailMetrics } from '@studio/routes/ExperimentDetailRoute/ExperimentDetailMetrics';
import { CircleAlert, X } from 'lucide-react';
import { type FC, useEffect, useState } from 'react';

interface ExperimentTraceCompareProps {
  workspace: string;
  experimentGroupName: string;
  primaryExperimentName: string;
  primaryTraceId: string;
  compareExperimentName: string;
  /** test_case_id from the primary trace, used to look up the matching session in the compare experiment. */
  testCaseId: string | null | undefined;
  /** True while the primary trace fetch (the source of `testCaseId`) is still in flight. */
  isPrimaryTraceLoading: boolean;
  /** Rendered in the compare page's PageHeader slotActions (the "Comparing to…" selector). */
  slotHeaderActions?: React.ReactNode;
  /** Called when the user closes the comparison (either column's ✕ button). */
  onClose: () => void;
}

/** Card header for each compare column: experiment name as heading, metrics bar, and close button. */
const CompareColumnHeader: FC<{ experimentName: string; onClose: () => void }> = ({
  experimentName,
  onClose,
}) => (
  <div className="shrink-0 border-b border-base bg-surface-raised px-density-2xl py-density-lg">
    <div className="mb-density-md flex items-center justify-between">
      <h2 className="text-base font-semibold text-content-primary">{experimentName}</h2>
      <button
        aria-label="Close comparison"
        className="text-content-secondary hover:text-content-primary"
        onClick={onClose}
      >
        <X size={16} aria-hidden />
      </button>
    </div>
    <ExperimentDetailMetrics experimentName={experimentName} />
  </div>
);

/** Shown in the right column when the compare experiment has no matching session. */
const CompareNotFound: FC<{ testCaseId: string }> = ({ testCaseId }) => (
  <div className="flex h-full flex-col items-center justify-center gap-3 p-density-2xl text-center">
    <CircleAlert className="h-10 w-10 text-status-warning" aria-hidden />
    <p className="font-semibold text-content-primary">Test case not available</p>
    <p className="max-w-sm text-sm text-content-secondary">
      Test case <code className="font-mono">{testCaseId}</code> was not run for this experiment.
    </p>
  </div>
);

/** Shown in the right column when the primary trace has no test_case_id to match on. */
const CompareNoTestCaseId: FC = () => (
  <div className="flex h-full flex-col items-center justify-center gap-3 p-density-2xl text-center">
    <CircleAlert className="h-10 w-10 text-status-warning" aria-hidden />
    <p className="font-semibold text-content-primary">Cannot compare</p>
    <p className="max-w-sm text-sm text-content-secondary">
      This trace has no test case ID. Comparison requires a producer-supplied test case ID.
    </p>
  </div>
);

/**
 * One trace column with its own span selection. Rendered with key={traceId}
 * so switching the compared trace remounts it and drops the stale selection —
 * no reset effect needed.
 */
const CompareTraceColumn: FC<{ workspace: string; traceId: string }> = ({ workspace, traceId }) => {
  const [linkedSpanId, setLinkedSpanId] = useState<string | null>(null);
  return (
    <IntakeTraceDetailView
      workspace={workspace}
      traceId={traceId}
      disableBreadcrumbs
      hidePageHeader
      forceListView
      linkedSpanId={linkedSpanId}
      onLinkedSpanIdChange={setLinkedSpanId}
    />
  );
};

/**
 * Side-by-side trace comparison view.
 *
 * Left column: primary trace for `primaryExperimentName`.
 * Right column: the matching session from `compareExperimentName` (looked up via
 * `test_case_id`), or an error state if no match exists.
 */
export const ExperimentTraceCompare: FC<ExperimentTraceCompareProps> = ({
  workspace,
  experimentGroupName,
  primaryExperimentName,
  primaryTraceId,
  compareExperimentName,
  testCaseId,
  isPrimaryTraceLoading,
  slotHeaderActions,
  onClose,
}) => {
  const { setBreadcrumbs } = useBreadcrumbs();

  const breadcrumbs: BreadcrumbsItemProps[] = [
    { slotLabel: 'Experiment Groups', href: getExperimentRoute(workspace) },
    {
      slotLabel: experimentGroupName,
      href: getExperimentGroupDetailRoute(workspace, experimentGroupName),
    },
    { slotLabel: 'Test case comparison' },
  ];

  // Set the breadcrumb trail once from this component; both inner views
  // have disableBreadcrumbs so they don't overwrite it.
  useEffect(() => {
    setBreadcrumbs(breadcrumbs);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [setBreadcrumbs, workspace, experimentGroupName]);

  const compareState = useCompareSession({
    workspace,
    compareExperimentName,
    testCaseId,
    isTestCaseIdLoading: isPrimaryTraceLoading,
  });

  const renderRightColumn = () => {
    switch (compareState.status) {
      case 'loading':
        return <Loading description="Loading comparison trace…" />;
      case 'no-test-case-id':
        return <CompareNoTestCaseId />;
      case 'not-found':
        return <CompareNotFound testCaseId={compareState.testCaseId} />;
      case 'found':
        return (
          <CompareTraceColumn
            key={compareState.session.trace_id}
            workspace={workspace}
            traceId={compareState.session.trace_id}
          />
        );
    }
  };

  return (
    <AccessibleTitle title="Test case comparison">
      <Stack className="h-full min-h-0" gap="0">
        <div className="shrink-0 border-b border-base px-density-2xl py-density-lg">
          <PageHeader
            className="p-0"
            slotHeading="Test case comparison"
            slotDescription="Compare multiple test cases from compatible experiments"
            slotActions={slotHeaderActions}
          />
        </div>
        <div className="flex min-h-0 flex-1 divide-x divide-base">
          {/* Left column — primary experiment */}
          <div className="flex min-w-0 flex-1 flex-col">
            <CompareColumnHeader experimentName={primaryExperimentName} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-auto">
              <CompareTraceColumn
                key={primaryTraceId}
                workspace={workspace}
                traceId={primaryTraceId}
              />
            </div>
          </div>
          {/* Right column — comparison experiment */}
          <div className="flex min-w-0 flex-1 flex-col">
            <CompareColumnHeader experimentName={compareExperimentName} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-auto">{renderRightColumn()}</div>
          </div>
        </div>
      </Stack>
    </AccessibleTitle>
  );
};
