// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { KVPair } from '@nemo/common/src/components/KVPair';
import { RelativeTime } from '@nemo/common/src/components/RelativeTime';
import { useGuardrailsGetGuardrailConfig } from '@nemo/sdk/generated/platform/api';
import { Badge, Flex, Stack, Text } from '@nvidia/foundations-react-core';
import { countRails } from '@studio/components/dataViews/GuardrailsDataView/guardrailUtils';
import { Loading } from '@studio/components/Layouts/Loading';
import { ROUTE_PARAMS } from '@studio/constants/routes';
import { useWorkspaceFromPath } from '@studio/hooks/useWorkspaceFromPath';
import { BehaviorSection } from '@studio/routes/guardrails/GuardrailConfigTab/BehaviorSection';
import { listConfiguredDetectors } from '@studio/routes/guardrails/GuardrailConfigTab/detectors';
import { DetectorsSection } from '@studio/routes/guardrails/GuardrailConfigTab/DetectorsSection';
import { LlmSection } from '@studio/routes/guardrails/GuardrailConfigTab/LlmSection';
import { PipelineSection } from '@studio/routes/guardrails/GuardrailConfigTab/PipelineSection';
import { RawConfigSection } from '@studio/routes/guardrails/GuardrailConfigTab/RawConfigSection';
import { useRequiredPathParams } from '@studio/util/hooks/useRequiredPathParams';
import type { FC } from 'react';

export const GuardrailConfigTab: FC = () => {
  const workspace = useWorkspaceFromPath();
  const { guardrailConfigName } = useRequiredPathParams([ROUTE_PARAMS.guardrailConfigName]);

  const { data: config, isPending } = useGuardrailsGetGuardrailConfig(workspace, guardrailConfigName, {
    query: { enabled: Boolean(workspace && guardrailConfigName) },
  });

  if (isPending) {
    return <Loading description="Loading configuration..." />;
  }
  if (!config) {
    return null;
  }

  const data = config.data;
  const rails = data?.rails;
  const modelCount = data?.models?.length ?? 0;
  const railCount = countRails(data);
  const detectorCount = listConfiguredDetectors(rails).length;
  const passthrough = data?.passthrough === true;

  return (
    <Stack className="gap-density-xl">
      <Stack className="gap-density-md">
        {config.description ? (
          <KVPair
            label="Description"
            orientation="horizontal"
            size="medium"
            truncate={false}
            value={config.description}
          />
        ) : null}
        <KVPair label="Models" orientation="horizontal" size="medium" value={String(modelCount)} />
        <KVPair label="Rails" orientation="horizontal" size="medium" value={String(railCount)} />
        <KVPair
          label="Detectors"
          orientation="horizontal"
          size="medium"
          value={String(detectorCount)}
        />
        <KVPair
          label="Created"
          orientation="horizontal"
          size="medium"
          value={
            config.created_at ? (
              <RelativeTime datetime={config.created_at} focusableForTooltip={false} />
            ) : (
              '—'
            )
          }
        />
        <KVPair
          label="Updated"
          orientation="horizontal"
          size="medium"
          value={
            config.updated_at ? (
              <RelativeTime datetime={config.updated_at} focusableForTooltip={false} />
            ) : (
              '—'
            )
          }
        />
        {passthrough ? (
          <Flex align="center" gap="density-sm">
            <Badge color="yellow" kind="solid">
              Passthrough
            </Badge>
            <Text kind="body/regular/xs" className="text-text-secondary">
              The prompt passes through unaltered; rails observe but do not modify it.
            </Text>
          </Flex>
        ) : null}
      </Stack>

      {data ? (
        <>
          <PipelineSection rails={rails} />
          <DetectorsSection rails={rails} />
          <LlmSection data={data} />
          <BehaviorSection data={data} />
          <RawConfigSection data={data} />
        </>
      ) : null}
    </Stack>
  );
};
