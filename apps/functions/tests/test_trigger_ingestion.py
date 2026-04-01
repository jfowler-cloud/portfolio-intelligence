"""Tests for trigger_ingestion Lambda handler."""

import json
import os
import pytest
import boto3
from unittest.mock import patch, MagicMock
from moto import mock_aws


@pytest.fixture
def aws_env():
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["VECTORS_BUCKET"] = "test-vectors-bucket"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"
    os.environ["INGESTION_WORKFLOW_ARN"] = "arn:aws:states:us-east-1:123456789:stateMachine:test"


def _create_sources_table():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PI-Sources",
        KeySchema=[{"AttributeName": "sourceId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "sourceId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    return dynamodb


@mock_aws
def test_sfn_mode_returns_sources(aws_env, lambda_context):
    """Test SFN mode returns source list for Map state."""
    dynamodb = _create_sources_table()
    sources = dynamodb.Table("PI-Sources")
    sources.put_item(Item={
        "sourceId": "psp",
        "name": "PSP",
        "tables": [{"tableName": "PSP-Projects", "fields": ["projectId"]}],
    })
    sources.put_item(Item={
        "sourceId": "idea-fairy",
        "name": "Idea Fairy",
        "tables": [{"tableName": "IF-Ideas", "fields": ["ideaId"]}],
    })

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({}, lambda_context)

    assert "sources" in result
    assert len(result["sources"]) == 2
    source_ids = [s["sourceId"] for s in result["sources"]]
    assert "psp" in source_ids
    assert "idea-fairy" in source_ids


@mock_aws
def test_sfn_mode_handles_string_tables(aws_env, lambda_context):
    """Test SFN mode handles tables stored as JSON string."""
    dynamodb = _create_sources_table()
    sources = dynamodb.Table("PI-Sources")
    sources.put_item(Item={
        "sourceId": "test",
        "name": "Test",
        "tables": json.dumps([{"tableName": "Test-Table", "fields": ["id"]}]),
    })

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({}, lambda_context)
    assert len(result["sources"]) == 1
    assert result["sources"][0]["tables"][0]["tableName"] == "Test-Table"


@mock_aws
def test_sfn_mode_skips_invalid_tables(aws_env, lambda_context):
    """Test SFN mode skips sources with invalid tables JSON."""
    dynamodb = _create_sources_table()
    sources = dynamodb.Table("PI-Sources")
    sources.put_item(Item={"sourceId": "bad", "name": "Bad", "tables": "not valid json {"})
    sources.put_item(Item={
        "sourceId": "good",
        "name": "Good",
        "tables": [{"tableName": "Good-Table", "fields": ["id"]}],
    })

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({}, lambda_context)
    assert len(result["sources"]) == 1
    assert result["sources"][0]["sourceId"] == "good"


@mock_aws
@patch("trigger_ingestion.handler.boto3.client")
def test_manual_mode_starts_workflow(mock_client, aws_env, lambda_context):
    """Test manual mode starts the Step Functions workflow."""
    _create_sources_table()

    mock_sfn = MagicMock()
    mock_client.return_value = mock_sfn

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({"manual": True}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert "started" in body["message"].lower()
    mock_sfn.start_execution.assert_called_once()


@mock_aws
def test_manual_mode_missing_arn(aws_env, lambda_context):
    """Test manual mode returns 500 when INGESTION_WORKFLOW_ARN is missing."""
    _create_sources_table()
    os.environ["INGESTION_WORKFLOW_ARN"] = ""

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({"manual": True}, lambda_context)
    assert result["statusCode"] == 500

    # Restore
    os.environ["INGESTION_WORKFLOW_ARN"] = "arn:aws:states:us-east-1:123456789:stateMachine:test"


@mock_aws
def test_invalid_json_body(aws_env, lambda_context):
    """Test handler returns 400 for invalid JSON body."""
    _create_sources_table()

    import sys
    sys.modules.pop("trigger_ingestion.handler", None)
    from trigger_ingestion.handler import handler

    result = handler({"body": "not valid json {"}, lambda_context)
    assert result["statusCode"] == 400
