# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Unit tests for OpenShellExecutorConfig."""

from __future__ import annotations

import pytest
from nemo_deployments_plugin.backends.openshell.config import OpenShellExecutorConfig
from pydantic import ValidationError


def test_defaults_target_local_plaintext() -> None:
    config = OpenShellExecutorConfig()
    assert config.grpc_target() == "127.0.0.1:18080"
    assert config.use_insecure() is True


def test_https_endpoint_implies_tls() -> None:
    config = OpenShellExecutorConfig(gateway_endpoint="https://gw.example:443")
    assert config.grpc_target() == "gw.example:443"
    assert config.use_insecure() is False


def test_insecure_override_forces_plaintext() -> None:
    config = OpenShellExecutorConfig(gateway_endpoint="https://gw.example:443", insecure=True)
    assert config.use_insecure() is True


def test_invalid_endpoint_rejected() -> None:
    with pytest.raises(ValidationError):
        OpenShellExecutorConfig(gateway_endpoint="not-a-url")
