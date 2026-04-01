"""Tests for get_session and list_sessions Lambdas."""

import json
import os
import pytest
import boto3
from moto import mock_aws


@pytest.fixture
def aws_env():
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["VECTORS_BUCKET"] = "test-vectors-bucket"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"


def _create_tables():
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
def test_get_session_returns_messages(aws_env, lambda_context):
    """Test get_session returns session messages."""
    dynamodb = _create_tables()

    sessions = dynamodb.Table("PI-ChatSessions")
    sessions.put_item(Item={"userId": "user1", "sessionId": "s1", "title": "Test"})

    messages = dynamodb.Table("PI-ChatMessages")
    messages.put_item(Item={"sessionId": "s1", "messageId": "m1", "role": "user", "content": "Hello", "createdAt": 1000})
    messages.put_item(Item={"sessionId": "s1", "messageId": "m2", "role": "assistant", "content": "Hi!", "createdAt": 1001})

    from get_session.handler import handler

    result = handler({"userId": "user1", "sessionId": "s1"}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert len(body["messages"]) == 2


@mock_aws
def test_get_session_missing_id(aws_env, lambda_context):
    """Test get_session returns 400 without sessionId."""
    _create_tables()

    from get_session.handler import handler

    result = handler({"userId": "user1"}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_get_session_missing_user(aws_env, lambda_context):
    """Test get_session returns 400 without userId."""
    _create_tables()

    from get_session.handler import handler

    result = handler({"sessionId": "s1"}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_get_session_wrong_user(aws_env, lambda_context):
    """Test get_session returns 404 for wrong userId."""
    dynamodb = _create_tables()
    sessions = dynamodb.Table("PI-ChatSessions")
    sessions.put_item(Item={"userId": "user1", "sessionId": "s1", "title": "Test"})

    from get_session.handler import handler

    result = handler({"userId": "user2", "sessionId": "s1"}, lambda_context)
    assert result["statusCode"] == 404


@mock_aws
def test_list_sessions(aws_env, lambda_context):
    """Test list_sessions returns user's sessions."""
    dynamodb = _create_tables()

    sessions = dynamodb.Table("PI-ChatSessions")
    sessions.put_item(Item={"userId": "user1", "sessionId": "s1", "title": "Chat 1", "createdAt": 1000})
    sessions.put_item(Item={"userId": "user1", "sessionId": "s2", "title": "Chat 2", "createdAt": 2000})
    sessions.put_item(Item={"userId": "user2", "sessionId": "s3", "title": "Other user", "createdAt": 3000})

    from list_sessions.handler import handler

    result = handler({"userId": "user1"}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert len(body["sessions"]) == 2


@mock_aws
def test_list_sessions_missing_user(aws_env, lambda_context):
    """Test list_sessions returns 400 without userId."""
    _create_tables()

    from list_sessions.handler import handler

    result = handler({}, lambda_context)
    assert result["statusCode"] == 400
