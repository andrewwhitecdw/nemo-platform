// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { useListExperimentSessions } from '@nemo/sdk/generated/platform/api';
import type { ExperimentSessionResponse } from '@nemo/sdk/generated/platform/schema';

export type CompareSessionState =
  | { status: 'loading' }
  | { status: 'no-test-case-id' }
  | { status: 'not-found'; testCaseId: string }
  | { status: 'found'; session: ExperimentSessionResponse };

/**
 * Looks up the session in `compareExperimentName` that matches `testCaseId`.
 *
 * Returns a discriminated union so callers can handle each case without
 * null-checking multiple fields.
 */
export function useCompareSession({
  workspace,
  compareExperimentName,
  testCaseId,
  isTestCaseIdLoading = false,
}: {
  workspace: string;
  compareExperimentName: string;
  testCaseId: string | null | undefined;
  /** True while the primary trace (the source of `testCaseId`) is still loading. */
  isTestCaseIdLoading?: boolean;
}): CompareSessionState {
  const enabled = Boolean(testCaseId);

  const { data, isLoading } = useListExperimentSessions(
    workspace,
    compareExperimentName,
    { filter: { test_case_id: testCaseId ?? '' }, page_size: 1 },
    { query: { enabled } }
  );

  if (isTestCaseIdLoading && !testCaseId) {
    return { status: 'loading' };
  }

  if (!testCaseId) {
    return { status: 'no-test-case-id' };
  }

  if (isLoading) {
    return { status: 'loading' };
  }

  const session = data?.data?.[0];
  if (!session) {
    return { status: 'not-found', testCaseId };
  }

  return { status: 'found', session };
}
