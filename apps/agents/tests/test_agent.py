"""Tests for chat agent creation."""

import os
from unittest.mock import patch, MagicMock


def test_create_chat_agent():
    """Test agent is created with correct tools and model."""
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model-id"

    with patch("chat_agent.agent.Agent") as MockAgent:
        mock_instance = MagicMock()
        MockAgent.return_value = mock_instance

        from chat_agent.agent import create_chat_agent
        agent = create_chat_agent()

        MockAgent.assert_called_once()
        call_kwargs = MockAgent.call_args[1]

        # Verify system prompt
        assert "Portfolio Intelligence" in call_kwargs["system_prompt"]
        assert "cite" in call_kwargs["system_prompt"].lower()

        # Verify tools registered
        tool_names = [t.tool_name for t in call_kwargs["tools"]]
        assert "search_documents" in tool_names
        assert "get_project_metrics" in tool_names
        assert "generate_chart_config" in tool_names
        assert "get_recent_findings" in tool_names

        assert agent == mock_instance
