"""Tests for get_config, update_config, and seed_sources Lambdas."""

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
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["VECTORS_BUCKET"] = "test-vectors-bucket"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"


def create_config_tables():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PI-Config",
        KeySchema=[{"AttributeName": "configKey", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "configKey", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    dynamodb.create_table(
        TableName="PI-Sources",
        KeySchema=[{"AttributeName": "sourceId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "sourceId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    return dynamodb


@mock_aws
def test_get_config_all(aws_env, lambda_context):
    """Test get_config returns all config and sources."""
    dynamodb = create_config_tables()
    config = dynamodb.Table("PI-Config")
    config.put_item(Item={"configKey": "modelTier", "value": "testing"})

    sources = dynamodb.Table("PI-Sources")
    sources.put_item(Item={"sourceId": "psp", "name": "PSP"})

    from get_config.handler import handler

    result = handler({}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert len(body["config"]) == 1
    assert len(body["sources"]) == 1


@mock_aws
def test_get_config_by_key(aws_env, lambda_context):
    """Test get_config returns specific key."""
    dynamodb = create_config_tables()
    config = dynamodb.Table("PI-Config")
    config.put_item(Item={"configKey": "modelTier", "value": "testing"})

    from get_config.handler import handler

    result = handler({"configKey": "modelTier"}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["config"]["configKey"] == "modelTier"


@mock_aws
def test_update_config(aws_env, lambda_context):
    """Test update_config writes a value."""
    create_config_tables()

    from update_config.handler import handler

    result = handler({"configKey": "testKey", "value": "testValue"}, lambda_context)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert "updated" in body["message"].lower()


@mock_aws
def test_update_config_missing_key(aws_env, lambda_context):
    """Test update_config returns 400 without configKey."""
    create_config_tables()

    from update_config.handler import handler

    result = handler({"value": "something"}, lambda_context)
    assert result["statusCode"] == 400


@mock_aws
def test_seed_sources(aws_env):
    """Test seed_sources creates source entries."""
    create_config_tables()

    from seed_sources.handler import handler

    result = handler({"RequestType": "Create"}, None)

    assert result["status"] == "SUCCESS"

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    sources = dynamodb.Table("PI-Sources")
    resp = sources.scan()
    assert len(resp["Items"]) == 5


@mock_aws
def test_seed_sources_idempotent(aws_env):
    """Test seed_sources is idempotent (attribute_not_exists)."""
    create_config_tables()

    from seed_sources.handler import handler

    handler({"RequestType": "Create"}, None)
    handler({"RequestType": "Update"}, None)

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    sources = dynamodb.Table("PI-Sources")
    resp = sources.scan()
    assert len(resp["Items"]) == 5


@mock_aws
def test_seed_sources_delete(aws_env):
    """Test seed_sources delete is a no-op."""
    create_config_tables()

    from seed_sources.handler import handler

    result = handler({"RequestType": "Delete"}, None)
    assert result["status"] == "SUCCESS"
