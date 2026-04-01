"""Tests for chat_handler Lambda."""

import json
import os
import sys
import pytest
import boto3
from unittest.mock import MagicMock
from moto import mock_aws


@pytest.fixture
def aws_env():
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["VECTORS_BUCKET"] = "test-vectors-bucket"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"


def _create_chat_tables():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PI-ChatSessions",
        KeySchema=[
            {"AttributeName": "userId", "KeyType": "HASH"},
            {"AttributeName": "sessionId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "userId", "AttributeType": "S"},
            {"AttributeName": "sessionId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    dynamodb.create_table(
        TableName="PI-ChatMessages",
        KeySchema=[
            {"AttributeName": "sessionId", "KeyType": "HASH"},
            {"AttributeName": "messageId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "sessionId", "AttributeType": "S"},
            {"AttributeName": "messageId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    return dynamodb


@mock_aws
def test_chat_handler_creates_session(aws_env, lambda_context):
    """Test chat handler creates a session and stores messages."""
    _create_chat_tables()

    mock_agent_module = MagicMock()
    mock_agent = MagicMock()
    mock_agent.return_value = "Test response from agent"
    mock_agent_module.create_chat_agent.return_value = mock_agent
    sys.modules["chat_agent.agent"] = mock_agent_module

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    event = {
        "userId": "user1",
        "sessionId": "session1",
        "message": "What is the test coverage?",
    }

    result = handler(event, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["sessionId"] == "session1"
    assert body["content"] == "Test response from agent"

    sys.modules.pop("chat_agent.agent", None)


@mock_aws
def test_chat_handler_missing_message(aws_env, lambda_context):
    """Test chat handler returns 400 for missing message."""
    _create_chat_tables()

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    result = handler({"userId": "user1"}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_chat_handler_missing_userId(aws_env, lambda_context):
    """Test chat handler returns 400 for missing userId."""
    _create_chat_tables()

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    result = handler({"message": "hello"}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_chat_handler_whitespace_message(aws_env, lambda_context):
    """Test chat handler rejects whitespace-only message."""
    _create_chat_tables()

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    result = handler({"userId": "user1", "message": "   "}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_chat_handler_agent_returns_dict(aws_env, lambda_context):
    """Test chat handler handles dict result from agent."""
    _create_chat_tables()

    mock_agent_module = MagicMock()
    mock_agent = MagicMock()
    mock_agent.return_value = {"content": "Chart response", "outputData": {"type": "chart", "chartType": "bar"}}
    mock_agent_module.create_chat_agent.return_value = mock_agent
    sys.modules["chat_agent.agent"] = mock_agent_module

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    event = {"userId": "user1", "sessionId": "s1", "message": "show chart"}
    result = handler(event, lambda_context)
    body = json.loads(result["body"])

    assert body["content"] == "Chart response"
    assert body["outputData"]["type"] == "chart"

    sys.modules.pop("chat_agent.agent", None)


@mock_aws
def test_chat_handler_agent_exception(aws_env, lambda_context):
    """Test chat handler gracefully handles agent errors."""
    _create_chat_tables()

    mock_agent_module = MagicMock()
    mock_agent = MagicMock()
    mock_agent.side_effect = RuntimeError("Bedrock timeout")
    mock_agent_module.create_chat_agent.return_value = mock_agent
    sys.modules["chat_agent.agent"] = mock_agent_module

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    event = {"userId": "user1", "sessionId": "s1", "message": "test"}
    result = handler(event, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert "error" in body["content"].lower()

    sys.modules.pop("chat_agent.agent", None)


@mock_aws
def test_chat_handler_auto_generates_sessionId(aws_env, lambda_context):
    """Test chat handler generates sessionId when not provided."""
    _create_chat_tables()

    mock_agent_module = MagicMock()
    mock_agent = MagicMock()
    mock_agent.return_value = "response"
    mock_agent_module.create_chat_agent.return_value = mock_agent
    sys.modules["chat_agent.agent"] = mock_agent_module

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    event = {"userId": "user1", "message": "test without sessionId"}
    result = handler(event, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["sessionId"]  # auto-generated
    assert len(body["sessionId"]) > 5

    sys.modules.pop("chat_agent.agent", None)


@mock_aws
def test_chat_handler_json_body(aws_env, lambda_context):
    """Test chat handler parses JSON string body (API Gateway format)."""
    _create_chat_tables()

    mock_agent_module = MagicMock()
    mock_agent = MagicMock()
    mock_agent.return_value = "ok"
    mock_agent_module.create_chat_agent.return_value = mock_agent
    sys.modules["chat_agent.agent"] = mock_agent_module

    sys.modules.pop("chat_handler.handler", None)
    from chat_handler.handler import handler

    event = {"body": json.dumps({"userId": "user1", "message": "hello", "sessionId": "s1"})}
    result = handler(event, lambda_context)

    assert result["statusCode"] == 200

    sys.modules.pop("chat_agent.agent", None)
