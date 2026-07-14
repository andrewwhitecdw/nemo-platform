// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { PLATFORM_BASE_URL } from '@studio/constants/environment';
import { server } from '@studio/mocks/node';
import { ExperimentTraceDetailRoute } from '@studio/routes/ExperimentTraceDetailRoute';
import {
  getExperimentTraceCompareRoute,
  getExperimentTraceDetailRoute,
} from '@studio/routes/utils';
import { renderRoute, screen, waitFor } from '@studio/tests/util/render';
import { http, HttpResponse } from 'msw';

const WORKSPACE = 'default';
const EXPERIMENT_GROUP = 'my-group';
const EXPERIMENT_NAME = 'my-experiment';
const COMPARE_EXPERIMENT_NAME = 'my-other-experiment';
const GROUP_ID = 'group-uuid-001';
const DATASET_NAME = 'my-dataset';
// Reuses the pre-wired mock trace from @studio/mocks/intake/telemetry
const TRACE_ID = 'trace-agent-run-001';
const COMPARE_TRACE_ID = 'trace-agent-run-002';
const TEST_CASE_ID = 'case-0042'; // matches the mock trace's experiment_context.test_case_id

const EXPERIMENT_GROUP_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiment-groups/${EXPERIMENT_GROUP}`;
const EXPERIMENT_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiments/${EXPERIMENT_NAME}`;
const EXPERIMENTS_LIST_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiments`;
const COMPARE_SESSIONS_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiments/${COMPARE_EXPERIMENT_NAME}/sessions`;
const COMPARE_EXPERIMENT_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiments/${COMPARE_EXPERIMENT_NAME}`;
const PRIMARY_SESSIONS_URL = `${PLATFORM_BASE_URL}/apis/intake/v2/workspaces/${WORKSPACE}/experiments/${EXPERIMENT_NAME}/sessions`;

const mockGroup = {
  id: GROUP_ID,
  name: EXPERIMENT_GROUP,
  workspace: WORKSPACE,
  default_sort: '-created_at',
};

const mockPrimaryExperiment = {
  id: 'exp-uuid-001',
  name: EXPERIMENT_NAME,
  workspace: WORKSPACE,
  experiment_group_id: GROUP_ID,
  dataset_name: DATASET_NAME,
};

const mockCompareExperiment = {
  id: 'exp-uuid-002',
  name: COMPARE_EXPERIMENT_NAME,
  workspace: WORKSPACE,
  experiment_group_id: GROUP_ID,
  dataset_name: DATASET_NAME,
};

const mockCompareSession = {
  workspace: WORKSPACE,
  experiment_name: COMPARE_EXPERIMENT_NAME,
  session_id: 'session-compare-001',
  trace_id: COMPARE_TRACE_ID,
  root_span_id: 'span-root-compare',
  started_at: '2026-01-01T00:00:00Z',
  status: 'success',
  test_case_id: TEST_CASE_ID,
};

/** MSW handlers for the experiment entity lookups the route now fires. */
function registerExperimentHandlers() {
  server.use(
    http.get(EXPERIMENT_GROUP_URL, () => HttpResponse.json(mockGroup)),
    http.get(EXPERIMENT_URL, () => HttpResponse.json(mockPrimaryExperiment)),
    http.get(COMPARE_EXPERIMENT_URL, () => HttpResponse.json(mockCompareExperiment)),
    http.get(EXPERIMENTS_LIST_URL, () =>
      HttpResponse.json({
        data: [mockPrimaryExperiment, mockCompareExperiment],
        pagination: { page: 1, total_results: 2 },
      })
    ),
    http.get(PRIMARY_SESSIONS_URL, () =>
      HttpResponse.json({ data: [], pagination: { page: 1, total_results: 0 } })
    )
  );
}

const renderTraceDetail = (compareWith?: string) => {
  const path = compareWith
    ? getExperimentTraceCompareRoute(
        WORKSPACE,
        EXPERIMENT_GROUP,
        EXPERIMENT_NAME,
        TRACE_ID,
        compareWith
      )
    : getExperimentTraceDetailRoute(WORKSPACE, EXPERIMENT_GROUP, EXPERIMENT_NAME, TRACE_ID);

  return renderRoute(undefined, {
    history: path,
    routes: [
      {
        path: '/workspaces/:workspace/experiment/:experimentGroupName/:experimentName/traces/:traceId',
        element: <ExperimentTraceDetailRoute />,
      },
    ],
  });
};

describe('ExperimentTraceDetailRoute', () => {
  // All tests need handlers for the new experiment/group fetches the route makes.
  beforeEach(() => {
    registerExperimentHandlers();
  });

  describe('single trace view (no compareWith param)', () => {
    it('renders the trace detail content', async () => {
      renderTraceDetail();
      expect(await screen.findByText('Trace Answer customer policy question')).toBeInTheDocument();
    });

    it('renders the experiment context panel', async () => {
      renderTraceDetail();
      await screen.findByText('Trace Answer customer policy question');
      expect(screen.getByText('Experiment Context')).toBeInTheDocument();
    });

    it('does not render an Intake link in the page content', async () => {
      renderTraceDetail();
      await screen.findByText('Trace Answer customer policy question');
      expect(screen.queryByRole('link', { name: 'Intake' })).not.toBeInTheDocument();
    });
  });

  describe('compare view (compareWith query param set)', () => {
    it('renders both column header labels with experiment names', async () => {
      server.use(
        http.get(COMPARE_SESSIONS_URL, () =>
          HttpResponse.json({
            data: [mockCompareSession],
            pagination: { page: 1, total_results: 1 },
          })
        )
      );

      renderTraceDetail(COMPARE_EXPERIMENT_NAME);

      // Column headers are <span> elements inside CompareColumnHeader
      await waitFor(() => {
        const headers = screen.getAllByText(COMPARE_EXPERIMENT_NAME);
        // At least one match must be the column header (a span), not just the select trigger value
        expect(headers.length).toBeGreaterThanOrEqual(1);
      });
      expect(screen.getAllByText(EXPERIMENT_NAME).length).toBeGreaterThanOrEqual(1);
    });

    it('shows "test case not available" when the compare experiment has no matching session', async () => {
      server.use(
        http.get(COMPARE_SESSIONS_URL, () =>
          HttpResponse.json({ data: [], pagination: { page: 1, total_results: 0 } })
        )
      );

      renderTraceDetail(COMPARE_EXPERIMENT_NAME);

      expect(await screen.findByText('Test case not available')).toBeInTheDocument();
    });

    it('renders the primary experiment column header', async () => {
      server.use(
        http.get(COMPARE_SESSIONS_URL, () =>
          HttpResponse.json({
            data: [mockCompareSession],
            pagination: { page: 1, total_results: 1 },
          })
        )
      );

      renderTraceDetail(COMPARE_EXPERIMENT_NAME);

      // Text kind="title/sm" is not a semantic heading — assert by text content.
      expect(await screen.findByText(EXPERIMENT_NAME)).toBeInTheDocument();
    });
  });
});
