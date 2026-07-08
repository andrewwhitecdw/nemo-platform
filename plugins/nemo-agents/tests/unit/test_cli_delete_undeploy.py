# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Tests for ``nemo agents delete``, ``undeploy``, and ``deployments delete`` confirmation flags.

Verifies:
- Interactive confirmation prompts when ``--yes`` is not set
- Abort on user decline
- ``--yes`` / ``-y`` skips the prompt
- ``--all`` works as an alias for ``--agent`` on ``undeploy``
"""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest
from nemo_agents_plugin.cli import AgentsCLI
from typer.testing import CliRunner

runner = CliRunner()

_PATCH_PREFIX = "nemo_agents_plugin.cli"


@pytest.fixture
def app():
    """Build the ``nemo agents`` Typer app."""
    return AgentsCLI().get_cli()


def _delete_calls(mock_req: Any) -> list[Any]:
    """DELETE invocations recorded on a patched ``_api_request`` mock."""
    return [call for call in mock_req.call_args_list if call.args and call.args[0] == "DELETE"]


# ---------------------------------------------------------------------------
# nemo agents delete
# ---------------------------------------------------------------------------


class TestDeleteConfirmation:
    def test_delete_prompts_when_no_yes_flag(self, app) -> None:
        """Without --yes, the user is prompted; answering 'y' proceeds."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["delete", "my-agent"], input="y\n")

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1
        assert "deleted" in result.output.lower()

    def test_delete_aborts_when_user_declines(self, app) -> None:
        """Without --yes, answering 'n' aborts without calling the API."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["delete", "my-agent"], input="n\n")

        assert result.exit_code != 0
        mock_req.assert_not_called()

    @pytest.mark.parametrize("flag", ["--yes", "-y"])
    def test_delete_skips_prompt_with_yes_flag(self, app, flag: str) -> None:
        """--yes and -y both skip the confirmation prompt."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["delete", "my-agent", flag])

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1
        assert "deleted" in result.output.lower()


# ---------------------------------------------------------------------------
# nemo agents undeploy
# ---------------------------------------------------------------------------


def _mock_deployments_response(deployments: list[dict]) -> dict:
    """Build a fake paginated response for GET /deployments."""
    return {"data": deployments}


def _by_agent_side_effect(deployments: list[dict]):
    """Side effect for ``_api_request``: return the deployment list on GET, ``None`` on DELETE."""
    response = _mock_deployments_response(deployments)

    def _side_effect(method: str, *args: Any, **kwargs: Any) -> Any:
        if method == "GET":
            return response
        return None

    return _side_effect


class TestUndeployConfirmation:
    def test_undeploy_single_prompts_confirmation(self, app) -> None:
        """Undeploying a single deployment prompts for confirmation."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["undeploy", "dep-1"], input="y\n")

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1

    def test_undeploy_single_aborts_on_decline(self, app) -> None:
        """Declining the prompt does not call the API."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["undeploy", "dep-1"], input="n\n")

        assert result.exit_code != 0
        mock_req.assert_not_called()

    def test_undeploy_single_yes_skips_prompt(self, app) -> None:
        """--yes skips the confirmation for single deployment undeploy."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["undeploy", "dep-1", "--yes"])

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1

    def test_undeploy_by_agent_prompts_with_count(self, app) -> None:
        """Undeploying by --agent lists deployments, shows count in prompt, and deletes on 'y'."""
        deps = [
            {"name": "dep-1", "agent": "my-agent"},
            {"name": "dep-2", "agent": "my-agent"},
        ]
        with patch(f"{_PATCH_PREFIX}._api_request", side_effect=_by_agent_side_effect(deps)) as mock_req:
            result = runner.invoke(app, ["undeploy", "--agent", "my-agent"], input="y\n")

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 2

    def test_undeploy_by_agent_aborts_on_decline(self, app) -> None:
        """Declining the prompt after listing does not delete anything."""
        deps = [
            {"name": "dep-1", "agent": "my-agent"},
            {"name": "dep-2", "agent": "my-agent"},
        ]
        with patch(f"{_PATCH_PREFIX}._api_request", side_effect=_by_agent_side_effect(deps)) as mock_req:
            result = runner.invoke(app, ["undeploy", "--agent", "my-agent"], input="n\n")

        assert result.exit_code != 0
        assert len(_delete_calls(mock_req)) == 0

    def test_undeploy_all_flag_works_as_agent_alias(self, app) -> None:
        """--all is an alias for --agent on undeploy."""
        deps = [
            {"name": "dep-1", "agent": "my-agent"},
        ]
        with patch(f"{_PATCH_PREFIX}._api_request", side_effect=_by_agent_side_effect(deps)) as mock_req:
            result = runner.invoke(app, ["undeploy", "--all", "my-agent", "--yes"])

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1


# ---------------------------------------------------------------------------
# nemo agents deployments delete
# ---------------------------------------------------------------------------


class TestDeploymentsDeleteConfirmation:
    def test_deployments_delete_prompts_without_yes(self, app) -> None:
        """deployments delete prompts for confirmation."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["deployments", "delete", "dep-1"], input="y\n")

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1

    def test_deployments_delete_aborts_on_decline(self, app) -> None:
        """Declining aborts without calling the API."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["deployments", "delete", "dep-1"], input="n\n")

        assert result.exit_code != 0
        mock_req.assert_not_called()

    def test_deployments_delete_skips_with_yes(self, app) -> None:
        """--yes skips the confirmation prompt."""
        with patch(f"{_PATCH_PREFIX}._api_request") as mock_req:
            result = runner.invoke(app, ["deployments", "delete", "dep-1", "--yes"])

        assert result.exit_code == 0, result.output
        assert len(_delete_calls(mock_req)) == 1
