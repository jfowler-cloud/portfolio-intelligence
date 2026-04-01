"""Tests for ingest_data Lambda handler and adapters."""

import json
import os
import sys
import pytest
import boto3
from unittest.mock import patch, MagicMock
from moto import mock_aws


@pytest.fixture
def aws_env():
    """Set up environment variables for Lambda."""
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
    os.environ["EMBEDDING_MODEL_ID"] = "amazon.titan-embed-text-v2:0"


# ── Adapter Tests ──────────────────────────────────────────────────────────


@mock_aws
def test_build_documents(aws_env):
    """Test adapter builds documents from source table."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="TestSource-Items",
        KeySchema=[{"AttributeName": "itemId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "itemId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestSource-Items")
    table.put_item(Item={"itemId": "item1", "name": "Test Item", "status": "active"})

    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test-source",
        tables_config=[
            {"tableName": "TestSource-Items", "fields": ["itemId", "name", "status"]},
        ],
        last_ingested_at=0,
    )

    assert len(docs) == 1
    assert "Test Item" in docs[0]["text"]
    assert docs[0]["metadata"]["sourceId"] == "test-source"


@mock_aws
def test_build_documents_incremental(aws_env):
    """Test incremental ingestion skips old items."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="TestSource-Items",
        KeySchema=[{"AttributeName": "itemId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "itemId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestSource-Items")
    table.put_item(Item={"itemId": "old", "name": "Old", "createdAt": 1000})
    table.put_item(Item={"itemId": "new", "name": "New", "createdAt": 2000})

    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[
            {"tableName": "TestSource-Items", "fields": ["itemId", "name"], "timeField": "createdAt"},
        ],
        last_ingested_at=1500,
    )

    assert len(docs) == 1
    assert "New" in docs[0]["text"]


@mock_aws
def test_build_documents_singleton(aws_env):
    """Test singleton tables are always fully read."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="TestConfig",
        KeySchema=[{"AttributeName": "configId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "configId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestConfig")
    table.put_item(Item={"configId": "main", "kpis": "revenue,retention"})

    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[
            {"tableName": "TestConfig", "fields": ["configId", "kpis"], "singleton": True},
        ],
        last_ingested_at=99999,
    )

    assert len(docs) == 1
    assert "revenue" in docs[0]["text"]


@mock_aws
def test_build_documents_missing_table(aws_env):
    """Test graceful handling of missing tables."""
    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[
            {"tableName": "NonExistent-Table", "fields": ["id"]},
        ],
        last_ingested_at=0,
    )

    assert len(docs) == 0


@mock_aws
def test_build_documents_missing_tablename_key(aws_env):
    """Test graceful handling of config missing tableName."""
    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[{"fields": ["id"]}],
        last_ingested_at=0,
    )
    assert len(docs) == 0


@mock_aws
def test_build_documents_dict_and_list_fields(aws_env):
    """Test dict/list field values are serialized to JSON in text."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="TestComplex",
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestComplex")
    table.put_item(Item={"id": "1", "tags": ["a", "b"], "meta": {"key": "val"}})

    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[{"tableName": "TestComplex", "fields": ["id", "tags", "meta"]}],
        last_ingested_at=0,
    )
    assert len(docs) == 1
    assert '["a", "b"]' in docs[0]["text"]
    assert '"key"' in docs[0]["text"]


@mock_aws
def test_build_documents_string_timestamp(aws_env):
    """Test incremental with string timestamp that can't parse."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="TestStr",
        KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestStr")
    table.put_item(Item={"id": "1", "name": "X", "createdAt": "not-a-number"})

    from ingest_data.adapters import build_documents

    docs = build_documents(
        source_id="test",
        tables_config=[{"tableName": "TestStr", "fields": ["id", "name"], "timeField": "createdAt"}],
        last_ingested_at=100,
    )
    # String that can't convert to int → defaults to 0, which is <= 100, so skipped
    assert len(docs) == 0


# ── Repo Adapter Tests ─────────────────────────────────────────────────────


def test_build_repo_documents(aws_env):
    """Test build_repo_documents fetches files and builds documents."""
    mock_cc = MagicMock()
    mock_cc.get_file.return_value = {
        "fileContent": b"# My Project\n\nThis is the README with architecture details.",
    }
    mock_cc.exceptions = MagicMock()
    mock_cc.exceptions.FileDoesNotExistException = type("FileDoesNotExistException", (Exception,), {})

    with patch("ingest_data.adapters.codecommit", mock_cc):
        from ingest_data.adapters import build_repo_documents

        docs = build_repo_documents("test-proj", "test-repo", ["README.md"])

    assert len(docs) == 1
    assert "README.md" in docs[0]["text"]
    assert "My Project" in docs[0]["text"]
    assert docs[0]["metadata"]["sourceType"] == "repo-file"
    assert docs[0]["metadata"]["repository"] == "test-repo"


def test_build_repo_documents_missing_file(aws_env):
    """Test build_repo_documents skips missing files gracefully."""
    mock_cc = MagicMock()
    exc_class = type("FileDoesNotExistException", (Exception,), {})
    mock_cc.exceptions.FileDoesNotExistException = exc_class
    mock_cc.get_file.side_effect = exc_class("not found")

    with patch("ingest_data.adapters.codecommit", mock_cc):
        from ingest_data.adapters import build_repo_documents

        docs = build_repo_documents("test-proj", "test-repo", ["MISSING.md"])

    assert len(docs) == 0


def test_build_repo_documents_chunking(aws_env):
    """Test large files are chunked."""
    large_content = "x" * 15000  # Larger than CHUNK_SIZE (6000)
    mock_cc = MagicMock()
    mock_cc.get_file.return_value = {"fileContent": large_content.encode()}
    mock_cc.exceptions = MagicMock()
    mock_cc.exceptions.FileDoesNotExistException = type("FileDoesNotExistException", (Exception,), {})

    with patch("ingest_data.adapters.codecommit", mock_cc):
        from ingest_data.adapters import build_repo_documents

        docs = build_repo_documents("test-proj", "test-repo", ["CLAUDE.md"])

    assert len(docs) > 1
    assert "Chunk: 1/" in docs[0]["text"]
    assert docs[0]["metadata"]["chunk"].startswith("1/")


def test_build_full_repo_documents(aws_env):
    """Test full repo indexing walks tree, excludes tests, adds importance metadata."""
    mock_cc = MagicMock()
    mock_cc.get_folder.side_effect = lambda repositoryName, folderPath: {
        "/": {
            "files": [
                {"absolutePath": "README.md"},
                {"absolutePath": "config.json"},
                {"absolutePath": "handler.py"},
            ],
            "subFolders": [
                {"absolutePath": "tests"},
                {"absolutePath": "src"},
            ],
        },
        "src": {
            "files": [{"absolutePath": "src/agent.py"}],
            "subFolders": [],
        },
        "tests": {
            "files": [{"absolutePath": "tests/test_agent.py"}],
            "subFolders": [],
        },
    }.get(folderPath, {"files": [], "subFolders": []})

    mock_cc.get_file.side_effect = lambda repositoryName, filePath: {
        "fileContent": f"# Content of {filePath}".encode()
    }
    mock_cc.exceptions = MagicMock()
    mock_cc.exceptions.FileDoesNotExistException = type("FileDoesNotExistException", (Exception,), {})

    with patch("ingest_data.adapters.codecommit", mock_cc):
        from ingest_data.adapters import build_full_repo_documents

        docs = build_full_repo_documents("test-proj", "test-repo")

    # Should index README.md, config.json, handler.py, src/agent.py
    # Should exclude tests/test_agent.py
    assert len(docs) == 4
    file_paths = [d["metadata"]["filePath"] for d in docs]
    assert "README.md" in file_paths
    assert "src/agent.py" in file_paths
    assert "tests/test_agent.py" not in file_paths

    # Check importance metadata
    readme_doc = next(d for d in docs if d["metadata"]["filePath"] == "README.md")
    assert readme_doc["metadata"]["importance"] == "high"
    assert readme_doc["metadata"]["fileType"] == "documentation"

    handler_doc = next(d for d in docs if d["metadata"]["filePath"] == "handler.py")
    assert handler_doc["metadata"]["importance"] == "medium"
    assert handler_doc["metadata"]["fileType"] == "python"

    config_doc = next(d for d in docs if d["metadata"]["filePath"] == "config.json")
    assert config_doc["metadata"]["importance"] == "medium"
    assert config_doc["metadata"]["fileType"] == "config"


def test_build_full_repo_excludes_dirs(aws_env):
    """Test full repo indexing skips excluded directories."""
    mock_cc = MagicMock()
    mock_cc.get_folder.side_effect = lambda repositoryName, folderPath: {
        "/": {
            "files": [{"absolutePath": "app.py"}],
            "subFolders": [
                {"absolutePath": "node_modules"},
                {"absolutePath": "__pycache__"},
                {"absolutePath": "cdk.out"},
                {"absolutePath": "src"},
            ],
        },
        "src": {
            "files": [{"absolutePath": "src/main.py"}],
            "subFolders": [],
        },
    }.get(folderPath, {"files": [], "subFolders": []})

    mock_cc.get_file.side_effect = lambda repositoryName, filePath: {
        "fileContent": f"content of {filePath}".encode()
    }
    mock_cc.exceptions = MagicMock()
    mock_cc.exceptions.FileDoesNotExistException = type("FileDoesNotExistException", (Exception,), {})

    with patch("ingest_data.adapters.codecommit", mock_cc):
        from ingest_data.adapters import build_full_repo_documents

        docs = build_full_repo_documents("test-proj", "test-repo")

    # Should only index app.py and src/main.py, not anything in excluded dirs
    assert len(docs) == 2
    # get_folder should NOT have been called for node_modules, __pycache__, cdk.out
    folder_calls = [c.kwargs.get("folderPath", c.args[0] if c.args else "") for c in mock_cc.get_folder.call_args_list]
    assert "node_modules" not in folder_calls
    assert "__pycache__" not in folder_calls
    assert "cdk.out" not in folder_calls


# ── Handler Tests ──────────────────────────────────────────────────────────


def _create_ingest_tables():
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    for table_name, pk, sk in [
        ("PI-Documents", "sourceId", "documentId"),
        ("PI-Config", "configKey", None),
        ("PI-IngestionRuns", "runId", None),
    ]:
        schema = [{"AttributeName": pk, "KeyType": "HASH"}]
        attrs = [{"AttributeName": pk, "AttributeType": "S"}]
        if sk:
            schema.append({"AttributeName": sk, "KeyType": "RANGE"})
            attrs.append({"AttributeName": sk, "AttributeType": "S"})
        dynamodb.create_table(
            TableName=table_name, KeySchema=schema,
            AttributeDefinitions=attrs, BillingMode="PAY_PER_REQUEST",
        )

    # Source table to read from
    dynamodb.create_table(
        TableName="TestIngestSource",
        KeySchema=[{"AttributeName": "itemId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "itemId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("TestIngestSource")
    table.put_item(Item={"itemId": "i1", "name": "Item 1"})
    table.put_item(Item={"itemId": "i2", "name": "Item 2"})

    # S3 bucket
    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket="test-vectors-bucket")

    return dynamodb


@mock_aws
def test_handler_ingests_documents(aws_env, lambda_context):
    """Test full handler: reads source, embeds, stores docs + vectors."""
    _create_ingest_tables()

    # Mock bedrock (not available in moto)
    mock_bedrock = MagicMock()
    mock_bedrock.invoke_model.return_value = {
        "body": MagicMock(read=lambda: json.dumps({"embedding": [0.1, 0.2, 0.3]}).encode()),
    }

    sys.modules.pop("ingest_data.handler", None)
    with patch("ingest_data.handler.bedrock", mock_bedrock):
        from ingest_data.handler import handler

        event = {
            "sourceId": "test-src",
            "name": "Test Source",
            "tables": [{"tableName": "TestIngestSource", "fields": ["itemId", "name"]}],
        }

        result = handler(event, lambda_context)

    assert result["sourceId"] == "test-src"
    assert result["documentsIngested"] == 2
    assert "runId" in result
    assert "duration" in result

    # Verify docs stored in DynamoDB
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    docs_table = dynamodb.Table("PI-Documents")
    resp = docs_table.scan()
    assert len(resp["Items"]) == 2

    # Verify ingestion run recorded
    runs_table = dynamodb.Table("PI-IngestionRuns")
    resp = runs_table.scan()
    assert len(resp["Items"]) == 1
    assert resp["Items"][0]["status"] == "COMPLETED"

    # Verify vectors stored in S3
    s3 = boto3.client("s3", region_name="us-east-1")
    objs = s3.list_objects_v2(Bucket="test-vectors-bucket", Prefix="embeddings/test-src/")
    assert objs["KeyCount"] == 1


@mock_aws
def test_handler_no_documents(aws_env, lambda_context):
    """Test handler returns 0 when no new documents."""
    _create_ingest_tables()

    sys.modules.pop("ingest_data.handler", None)
    from ingest_data.handler import handler

    event = {
        "sourceId": "empty-src",
        "name": "Empty",
        "tables": [{"tableName": "NonExistent", "fields": ["id"]}],
    }

    result = handler(event, lambda_context)
    assert result["documentsIngested"] == 0


@mock_aws
def test_handler_incremental_with_lastIngestedAt(aws_env, lambda_context):
    """Test handler respects lastIngestedAt from config."""
    dynamodb = _create_ingest_tables()
    config = dynamodb.Table("PI-Config")
    config.put_item(Item={"configKey": "lastIngestedAt#test-src", "value": 9999999999})

    mock_bedrock = MagicMock()

    sys.modules.pop("ingest_data.handler", None)
    with patch("ingest_data.handler.bedrock", mock_bedrock):
        from ingest_data.handler import handler

        event = {
            "sourceId": "test-src",
            "tables": [{"tableName": "TestIngestSource", "fields": ["itemId"], "timeField": "createdAt"}],
        }
        result = handler(event, lambda_context)

    # All items are older than future timestamp, so nothing ingested
    assert result["documentsIngested"] == 0
    mock_bedrock.invoke_model.assert_not_called()


@mock_aws
def test_handler_uses_id_fallback(aws_env, lambda_context):
    """Test handler uses 'id' key when 'sourceId' missing."""
    _create_ingest_tables()

    sys.modules.pop("ingest_data.handler", None)
    from ingest_data.handler import handler

    event = {"id": "fallback-id", "tables": []}
    result = handler(event, lambda_context)
    assert result["sourceId"] == "fallback-id"
