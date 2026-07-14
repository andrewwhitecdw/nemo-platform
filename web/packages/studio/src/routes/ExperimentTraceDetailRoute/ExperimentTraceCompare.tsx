// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { useListExperimentSessions } from '@nemo/sdk/generated/platform/api';
import type { ExperimentSessionResponse } from '@nemo/sdk/generated/platform/schema';
import { Divider, Flex, PageHeader, Stack, Text } from '@nvidia/foundations-react-core';
import { AccessibleTitle } from '@studio/components/AccessibleTitle';
import { IntakeTraceDetailView } from '@studio/components/IntakeDetail/TraceDetailView';
import { Loading } from '@studio/components/Layouts/Loading';
import {
  type BreadcrumbsItemProps,
  useBreadcrumbs,
} from '@studio/providers/breadcrumbs/useBreadcrumbs';
import { useCompareSession } from '@studio/routes/ExperimentTraceDetailRoute/useCompareSession';
import { getExperimentGroupDetailRoute, getExperimentRoute } from '@studio/routes/utils';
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

// ── Metrics helpers ───────────────────────────────────────────────────────────

const fmtNum = (n?: number | null) => {
  if (n == null) return '—';
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}k`;
  return String(Math.round(n));
};

const fmtMs = (ms?: number | null) => {
  if (ms == null) return '—';
  const m = Math.floor(ms / 60_000);
  const s = Math.round((ms % 60_000) / 1_000);
  return m > 0 ? `${m}m ${s}s` : `${s}s`;
};

/** Picks the "correctness" score from evaluator_scores — prefers composite_score, then first entry. */
const pickCorrectness = (scores?: ExperimentSessionResponse['evaluator_scores']): number | null => {
  if (!scores) return null;
  const entry =
    scores['composite_score'] ??
    scores['correctness'] ??
    Object.values(scores)[0];
  return entry ?? null;
};

/**
 * Compact metrics card for a compare column.
 * Rendered as the slotSummary of IntakeTraceDetailView so it sits between
 * the column heading and the span accordions.
 */
const CompareColumnMetrics: FC<{ session?: ExperimentSessionResponse }> = ({ session }) => {
  const correctness = pickCorrectness(session?.evaluator_scores);

  return (
    <div className="mx-density-2xl mb-density-md rounded-sm border border-base p-density-lg">
      <Flex align="stretch" justify="between" gap="density-2xl">
        {/* Left: Correctness (align-self start per mockup) */}
        <Stack gap="density-xs" className="shrink-0">
          <Text kind="label/sm" className="text-content-secondary">
            Correctness
          </Text>
          <Text kind="title/sm">
            {correctness != null ? `${Math.round(correctness * 100)}%` : '—'}
          </Text>
        </Stack>

        {/* Right: compact KV row */}
        <Flex align="stretch" gap="density-lg">
          <Divider orientation="vertical" className="grow-0 self-stretch" />
          <Stack gap="density-xs">
            <Text kind="label/sm" className="text-content-secondary">Latency</Text>
            <Text kind="body/regular/sm">{fmtMs(session?.latency_ms)}</Text>
          </Stack>
          <Divider orientation="vertical" className="grow-0 self-stretch" />
          <Stack gap="density-xs">
            <Text kind="label/sm" className="text-content-secondary">Tkns In</Text>
            <Text kind="body/regular/sm">{fmtNum(session?.input_tokens)}</Text>
          </Stack>
          <Divider orientation="vertical" className="grow-0 self-stretch" />
          <Stack gap="density-xs">
            <Text kind="label/sm" className="text-content-secondary">Tkns Out</Text>
            <Text kind="body/regular/sm">{fmtNum(session?.output_tokens)}</Text>
          </Stack>
          <Divider orientation="vertical" className="grow-0 self-stretch" />
          <Stack gap="density-xs">
            <Text kind="label/sm" className="text-content-secondary">Cached Tkns</Text>
            <Text kind="body/regular/sm">{fmtNum(session?.cached_tokens)}</Text>
          </Stack>
        </Flex>
      </Flex>
    </div>
  );
};

// ── Column ────────────────────────────────────────────────────────────────────

/** Column header row: experiment name + close button. */
const CompareColumnHeading: FC<{ experimentName: string; onClose: () => void }> = ({
  experimentName,
  onClose,
}) => (
  <div className="flex shrink-0 items-center justify-between border-b border-base px-density-2xl py-density-md">
    <Text kind="title/sm">{experimentName}</Text>
    <button
      aria-label="Close comparison"
      className="text-content-secondary hover:text-content-primary"
      onClick={onClose}
    >
      <X size={16} aria-hidden />
    </button>
  </div>
);

/**
 * One trace column with its own span selection. Rendered with key={traceId}
 * so switching the compared trace remounts it and drops the stale selection —
 * no reset effect needed.
 */
const CompareTraceColumn: FC<{
  workspace: string;
  traceId: string;
  session?: ExperimentSessionResponse;
}> = ({ workspace, traceId, session }) => {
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
      slotSummary={<CompareColumnMetrics session={session} />}
    />
  );
};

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

// ── Main component ────────────────────────────────────────────────────────────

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

  useEffect(() => {
    setBreadcrumbs(breadcrumbs);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [setBreadcrumbs, workspace, experimentGroupName]);

  // Fetch the primary session so the left column can show evaluator scores.
  const { data: primarySessionPage } = useListExperimentSessions(
    workspace,
    primaryExperimentName,
    { filter: { test_case_id: testCaseId ?? '' }, page_size: 1 },
    { query: { enabled: Boolean(testCaseId) && !isPrimaryTraceLoading } }
  );
  const primarySession = primarySessionPage?.data?.[0];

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
            session={compareState.session}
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
            <CompareColumnHeading experimentName={primaryExperimentName} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-auto">
              <CompareTraceColumn
                key={primaryTraceId}
                workspace={workspace}
                traceId={primaryTraceId}
                session={primarySession}
              />
            </div>
          </div>
          {/* Right column — comparison experiment */}
          <div className="flex min-w-0 flex-1 flex-col">
            <CompareColumnHeading experimentName={compareExperimentName} onClose={onClose} />
            <div className="min-h-0 flex-1 overflow-auto">{renderRightColumn()}</div>
          </div>
        </div>
      </Stack>
    </AccessibleTitle>
  );
};
