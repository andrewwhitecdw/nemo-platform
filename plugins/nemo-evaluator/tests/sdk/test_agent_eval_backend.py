# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for the plugin evaluator's task-driven backend (``evaluate_tasks`` + ``as_backend``).

Proves the "single plugin backend that matches the SDK protocol" story: the executor implements
``evaluate_tasks`` (task-driven) alongside ``evaluate``/``evaluate_benchmark`` (dataset-driven), and
is injectable into ``Evaluator`` via ``client.evaluator.as_backend()``. The conversion helpers and the
end-to-end local run path are exercised directly.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import cast
from unittest.mock import MagicMock

import httpx
import pytest
from nemo_evaluator.jobs.agent_spec import AgentTarget, ModelTarget
from nemo_evaluator.sdk._executor import (
    _agent_eval_target_to_spec,
    _agent_task_to_input,
    _build_agent_eval_input_spec,
    _load_agent_eval_result,
    _SyncEvaluatorPluginExecutor,
)
from nemo_evaluator.sdk.fs_utils import EvaluatorLocalRunResult
from nemo_evaluator.sdk.resources import Evaluator as EvaluatorResource
from nemo_evaluator_sdk.agent_eval.persistence import persist_run
from nemo_evaluator_sdk.agent_eval.results import AgentEvalResult, AgentEvalSummary
from nemo_evaluator_sdk.agent_eval.scores import AgentEvalScoreStatus, AgentEvalTaskScore
from nemo_evaluator_sdk.agent_eval.tasks import AgentEvalRunConfig, AgentEvalTask
from nemo_evaluator_sdk.agent_eval.trials import AgentEvalTrial, AgentEvalTrialStatus, AgentOutput
from nemo_evaluator_sdk.enums import AgentFormat
from nemo_evaluator_sdk.execution.evaluator import Evaluator
from nemo_evaluator_sdk.metrics.exact_match import ExactMatchMetric
from nemo_evaluator_sdk.values import Agent, GenericAgent, Model, RunConfigOnline, RunConfigOnlineModel
from nemo_platform import NeMoPlatform


class _StubPlatform:
    """Minimal sync platform stub sufficient for local (in-process) agent-eval execution."""

    def __init__(self) -> None:
        self.base_url = "http://test:8000"
        self.workspace = "test-ws"
        self.default_headers = {"Authorization": "Bearer stub-token"}
        self.timeout = httpx.Timeout(30.0)
        self._client = MagicMock(spec=httpx.Client)


class _FakeRunner:
    """A live ``AgentTaskRunner`` — not serializable for a plugin job."""

    async def run_tasks(
        self, tasks: Sequence[AgentEvalTask], config: AgentEvalRunConfig | None = None
    ) -> list[AgentEvalTrial]:
        del tasks, config
        return []


def _model() -> Model:
    return Model(url="http://model.test/v1/chat/completions", name="test-model")


def _agent() -> Agent:
    return GenericAgent(
        url="http://agent.test",
        name="test-agent",
        format=AgentFormat.GENERIC,
        body={"question": "{{item.prompt}}"},
        response_path="$.answer",
    )


def _task() -> AgentEvalTask:
    return AgentEvalTask(
        id="task-1",
        intent="Answer the question.",
        inputs={"instruction": "What is 2+2?", "domain": "math"},
        reference={"expected": "4"},
        metrics=[ExactMatchMetric(reference="{{item.expected}}", candidate="{{item.model_output}}")],
        metadata={"benchmark": "demo"},
    )


def _trial() -> AgentEvalTrial:
    return AgentEvalTrial(
        id="t-1",
        task_id="task-1",
        status=AgentEvalTrialStatus.COMPLETED,
        output=AgentOutput(output_text="4"),
    )


# --- target conversion (runtime -> wire) -----------------------------------


def test_target_to_spec_maps_model_and_folds_run_config() -> None:
    config = AgentEvalRunConfig(prompt_template={"prompt": "{{item.instruction}}"}, params=RunConfigOnlineModel())
    spec = _agent_eval_target_to_spec(_model(), config)

    assert isinstance(spec, ModelTarget)
    assert spec.model.name == "test-model"
    assert spec.prompt_template == {"prompt": "{{item.instruction}}"}
    assert isinstance(spec.params, RunConfigOnlineModel)


def test_target_to_spec_maps_agent() -> None:
    spec = _agent_eval_target_to_spec(_agent(), AgentEvalRunConfig(params=RunConfigOnline()))

    assert isinstance(spec, AgentTarget)
    assert spec.agent.name == "test-agent"
    assert isinstance(spec.params, RunConfigOnline)


def test_target_to_spec_none_is_none() -> None:
    assert _agent_eval_target_to_spec(None, None) is None


def test_target_to_spec_rejects_live_runner() -> None:
    with pytest.raises(TypeError, match="AgentTaskRunner"):
        _agent_eval_target_to_spec(_FakeRunner(), None)


# --- task conversion (runtime -> wire) -------------------------------------


def test_task_to_input_bundles_metrics_and_narrows_inputs() -> None:
    from nemo_evaluator.shared.metric_bundles.defaults import resolve_default_metric_bundle_packager

    task = _task()
    packager = resolve_default_metric_bundle_packager(
        task.metrics, None, allow_cloudpickle_fallback=True, action="Running"
    )
    wire = _agent_task_to_input(task, metric_bundle_packager=packager)

    assert wire.id == "task-1"
    # Only wire-recognized inputs survive (``instruction``); ``domain`` is dropped.
    assert wire.inputs.instruction == "What is 2+2?"
    assert not hasattr(wire.inputs, "domain")
    assert len(wire.metrics) == 1
    assert {item.key: item.value for item in wire.metadata} == {"benchmark": "demo"}


def test_build_input_spec_carries_trials_and_run_config() -> None:
    from nemo_evaluator.shared.metric_bundles.defaults import resolve_default_metric_bundle_packager

    task = _task()
    packager = resolve_default_metric_bundle_packager(
        task.metrics, None, allow_cloudpickle_fallback=True, action="Running"
    )
    spec = _build_agent_eval_input_spec(
        tasks=[task],
        target=None,
        trials=[_trial()],
        config=AgentEvalRunConfig(parallelism=7, fail_fast=True, benchmark={"suite": "demo"}),
        metric_bundle_packager=packager,
    )

    assert spec.target is None
    assert spec.trials is not None and [t.id for t in spec.trials] == ["t-1"]
    assert spec.max_concurrent_tasks == 7
    assert spec.fail_fast is True
    assert spec.benchmark == {"suite": "demo"}


# --- bundle -> AgentEvalResult reconstruction ------------------------------


def test_load_agent_eval_result_rebuilds_from_bundle(tmp_path: Path) -> None:
    original = AgentEvalResult(
        run_id="run-42",
        tasks=[_task()],
        trials=[_trial()],
        scores=[
            AgentEvalTaskScore(
                id="s-1",
                run_id="run-42",
                task_id="task-1",
                trial_id="t-1",
                metric_type="exact_match",
                status=AgentEvalScoreStatus.COMPLETED,
            )
        ],
        summary=AgentEvalSummary(),
        benchmark={"suite": "demo"},
    )
    bundle_dir = tmp_path / "agent-eval"
    persist_run(original, bundle_dir)
    payload = EvaluatorLocalRunResult.model_validate(
        {"status": "completed", "artifact": {"name": "agent-eval-results", "artifact_url": f"file://{bundle_dir}"}}
    )

    loaded = _load_agent_eval_result(payload, tasks=[_task()])

    assert loaded.run_id == "run-42"
    assert [t.id for t in loaded.trials] == ["t-1"]
    assert [s.id for s in loaded.scores] == ["s-1"]
    assert loaded.benchmark == {"suite": "demo"}
    # Tasks come from the caller's originals (bundle tasks don't round-trip live metrics).
    assert [t.id for t in loaded.tasks] == ["task-1"]


# --- injectable backend seam -----------------------------------------------


def test_as_backend_returns_protocol_compatible_executor_usable_by_evaluator() -> None:
    resource = EvaluatorResource(cast(NeMoPlatform, _StubPlatform()))
    backend = resource.as_backend()

    assert callable(backend.evaluate_metric)
    assert callable(backend.evaluate_benchmark)
    assert callable(backend.evaluate_tasks)
    # Injecting it into the SDK Evaluator must be accepted (validated as a sync backend).
    Evaluator(backend)


# --- end-to-end: run tasks through the plugin's local job path --------------


def test_evaluate_tasks_runs_offline_trials_end_to_end() -> None:
    executor = _SyncEvaluatorPluginExecutor(platform=cast(NeMoPlatform, _StubPlatform()))

    result = executor.evaluate_tasks(tasks=[_task()], trials=[_trial()])

    assert isinstance(result, AgentEvalResult)
    assert [t.id for t in result.trials] == ["t-1"]
    assert [t.id for t in result.tasks] == ["task-1"]
    assert len(result.scores) == 1


def test_unified_evaluator_run_task_eval_through_plugin_backend() -> None:
    resource = EvaluatorResource(cast(NeMoPlatform, _StubPlatform()))
    evaluator = Evaluator(resource.as_backend())

    result = evaluator.run_task_eval_sync(tasks=[_task()], trials=[_trial()])

    assert isinstance(result, AgentEvalResult)
    assert [t.id for t in result.trials] == ["t-1"]
