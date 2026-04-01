"""Tests for shared config."""

import os


def test_config_defaults():
    """Test AppConfig has sensible defaults."""
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"

    from shared.config import AppConfig
    config = AppConfig()

    assert config.deployment_tier == "testing"
    assert config.documents_table == "PI-Documents"
    assert config.chat_sessions_table == "PI-ChatSessions"
    assert config.aws_region == "us-east-1"
