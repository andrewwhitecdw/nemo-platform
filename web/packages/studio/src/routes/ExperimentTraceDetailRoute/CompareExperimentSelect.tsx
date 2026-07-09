// SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import type { ExperimentResponse } from '@nemo/sdk/generated/platform/schema';
import {
  SelectContent,
  SelectItem,
  SelectListbox,
  SelectRoot,
  SelectTrigger,
  Spinner,
} from '@nvidia/foundations-react-core';
import { type FC } from 'react';

interface CompareExperimentSelectProps {
  /** All sibling experiments eligible for comparison (already filtered to same dataset). */
  experiments: ExperimentResponse[];
  /** Name of the primary experiment — excluded from the option list. */
  currentExperimentName: string;
  /** Currently selected comparison experiment name, or null when none is selected. */
  value: string | null;
  /** Called when the user picks a new experiment to compare against. */
  onChange: (experimentName: string) => void;
  /** Shows a spinner in the trigger while the experiments list is loading. */
  isLoading?: boolean;
}

/**
 * Dropdown that lets the user pick a sibling experiment to compare against.
 * Uses Foundations select primitives directly (no react-hook-form dependency).
 */
export const CompareExperimentSelect: FC<CompareExperimentSelectProps> = ({
  experiments,
  currentExperimentName,
  value,
  onChange,
  isLoading = false,
}) => {
  const options = experiments.filter((e) => e.name !== currentExperimentName);

  return (
    <SelectRoot value={value ?? ''} onValueChange={onChange}>
      <SelectTrigger
        className="min-w-[200px] border-1 nv-input"
        placeholder={isLoading ? 'Loading…' : 'Compare to…'}
        slotEnd={isLoading ? <Spinner size="small" aria-label="Loading experiments" /> : undefined}
        aria-label="Select experiment to compare"
      />
      <SelectContent className="w-(--radix-popper-anchor-width)">
        <SelectListbox>
          {options.length === 0 ? (
            <SelectItem value="__empty__" disabled>
              No other experiments in this group
            </SelectItem>
          ) : (
            options.map((exp) => (
              <SelectItem key={exp.name} value={exp.name}>
                {exp.name}
              </SelectItem>
            ))
          )}
        </SelectListbox>
      </SelectContent>
    </SelectRoot>
  );
};
