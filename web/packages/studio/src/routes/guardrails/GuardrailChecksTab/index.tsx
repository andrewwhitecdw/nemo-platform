// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { useGuardrailsGetGuardrailConfig } from '@nemo/sdk/generated/platform/api';
import { GuardrailChecksDataView } from '@studio/components/dataViews/GuardrailChecksDataView';
import { Loading } from '@studio/components/Layouts/Loading';
import { ROUTE_PARAMS } from '@studio/constants/routes';
import { useWorkspaceFromPath } from '@studio/hooks/useWorkspaceFromPath';
import { useRequiredPathParams } from '@studio/util/hooks/useRequiredPathParams';
import type { FC } from 'react';

export const GuardrailChecksTab: FC = () => {
  const workspace = useWorkspaceFromPath();
  const { guardrailConfigName } = useRequiredPathParams([ROUTE_PARAMS.guardrailConfigName]);

  const { data: config, isPending } = useGuardrailsGetGuardrailConfig(
    workspace,
    guardrailConfigName,
    { query: { enabled: Boolean(workspace && guardrailConfigName) } }
  );

  if (isPending) {
    return <Loading description="Loading checks..." />;
  }
  if (!config) {
    return null;
  }

  return <GuardrailChecksDataView workspace={workspace} configId={config.id} />;
};
