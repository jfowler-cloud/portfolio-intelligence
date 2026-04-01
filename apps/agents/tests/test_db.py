"""Tests for shared DynamoDB helpers."""

import os
import pytest
import boto3
from moto import mock_aws


@pytest.fixture
def aws_env():
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["VECTORS_BUCKET"] = "test-bucket"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"


def _create_all_tables():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PI-Documents",
        KeySchema=[
            {"AttributeName": "sourceId", "KeyType": "HASH"},
            {"AttributeName": "documentId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "sourceId", "AttributeType": "S"},
            {"AttributeName": "documentId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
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
    # A source table for query_source_table tests
    dynamodb.create_table(
        TableName="TestQueryTable",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    return dynamodb


@mock_aws
def test_query_documents(aws_env):
    """Test querying documents by source."""
    dynamodb = _create_all_tables()
    table = dynamodb.Table("PI-Documents")
    table.put_item(Item={"sourceId": "psp", "documentId": "d1", "text": "hello"})
    table.put_item(Item={"sourceId": "psp", "documentId": "d2", "text": "world"})
    table.put_item(Item={"sourceId": "other", "documentId": "d3", "text": "nope"})

    import shared.db
    shared.db._dynamodb = None

    from shared.db import query_documents
    docs = query_documents("psp")
    assert len(docs) == 2


@mock_aws
def test_get_config_value(aws_env):
    """Test getting a config value."""
    dynamodb = _create_all_tables()
    table = dynamodb.Table("PI-Config")
    table.put_item(Item={"configKey": "testKey", "value": "testVal"})

    import shared.db
    shared.db._dynamodb = None

    from shared.db import get_config_value
    item = get_config_value("testKey")
    assert item is not None
    assert item["value"] == "testVal"


@mock_aws
def test_get_config_value_missing(aws_env):
    """Test getting a missing config value returns None."""
    _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import get_config_value
    item = get_config_value("nonexistent")
    assert item is None


@mock_aws
def test_put_config_value(aws_env):
    """Test putting a config value."""
    dynamodb = _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import put_config_value, get_config_value
    put_config_value("myKey", {"value": "myVal"})
    item = get_config_value("myKey")
    assert item["value"] == "myVal"


@mock_aws
def test_get_all_sources(aws_env):
    """Test getting all sources."""
    dynamodb = _create_all_tables()
    table = dynamodb.Table("PI-Sources")
    table.put_item(Item={"sourceId": "psp", "name": "PSP"})
    table.put_item(Item={"sourceId": "if", "name": "Idea Fairy"})

    import shared.db
    shared.db._dynamodb = None

    from shared.db import get_all_sources
    sources = get_all_sources()
    assert len(sources) == 2


@mock_aws
def test_query_source_table_scan(aws_env):
    """Test querying source table with scan (no kwargs)."""
    dynamodb = _create_all_tables()
    table = dynamodb.Table("TestQueryTable")
    table.put_item(Item={"pk": "1", "name": "A"})
    table.put_item(Item={"pk": "2", "name": "B"})

    import shared.db
    shared.db._dynamodb = None

    from shared.db import query_source_table
    items = query_source_table("TestQueryTable")
    assert len(items) == 2


@mock_aws
def test_put_chat_message(aws_env):
    """Test storing a chat message."""
    _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import put_chat_message
    put_chat_message("s1", "m1", "user", "Hello")

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table("PI-ChatMessages")
    resp = table.get_item(Key={"sessionId": "s1", "messageId": "m1"})
    assert resp["Item"]["content"] == "Hello"
    assert resp["Item"]["role"] == "user"


@mock_aws
def test_put_chat_message_with_output_data(aws_env):
    """Test storing a chat message with output data."""
    _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import put_chat_message
    put_chat_message("s1", "m2", "assistant", "Here's a chart", {"type": "chart"})

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table("PI-ChatMessages")
    resp = table.get_item(Key={"sessionId": "s1", "messageId": "m2"})
    assert resp["Item"]["outputData"]["type"] == "chart"


@mock_aws
def test_ensure_session(aws_env):
    """Test creating/updating a session."""
    _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import ensure_session
    ensure_session("user1", "s1", "My Chat")

    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    table = dynamodb.Table("PI-ChatSessions")
    resp = table.get_item(Key={"userId": "user1", "sessionId": "s1"})
    assert resp["Item"]["title"] == "My Chat"

    # Call again — should not overwrite title
    ensure_session("user1", "s1", "Different Title")
    resp = table.get_item(Key={"userId": "user1", "sessionId": "s1"})
    assert resp["Item"]["title"] == "My Chat"  # unchanged


@mock_aws
def test_get_table(aws_env):
    """Test get_table returns a Table resource."""
    _create_all_tables()

    import shared.db
    shared.db._dynamodb = None

    from shared.db import get_table
    table = get_table("PI-Config")
    assert table.table_name == "PI-Config"
