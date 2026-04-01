"""Tests for chat agent tools."""

import os
import time
import pytest
import boto3
from unittest.mock import patch, MagicMock
from moto import mock_aws


@pytest.fixture
def aws_env():
    os.environ["AWS_DEFAULT_REGION"] = "us-east-1"
    os.environ["AWS_ACCESS_KEY_ID"] = "testing"
    os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
    os.environ["DOCUMENTS_TABLE"] = "PI-Documents"
    os.environ["CONFIG_TABLE"] = "PI-Config"
    os.environ["SOURCES_TABLE"] = "PI-Sources"
    os.environ["VECTORS_BUCKET"] = "test-bucket"
    os.environ["CHAT_SESSIONS_TABLE"] = "PI-ChatSessions"
    os.environ["CHAT_MESSAGES_TABLE"] = "PI-ChatMessages"
    os.environ["INGESTION_RUNS_TABLE"] = "PI-IngestionRuns"
    os.environ["DEPLOYMENT_TIER"] = "testing"
    os.environ["BEDROCK_MODEL_ID"] = "test-model"


# ── get_project_metrics ────────────────────────────────────────────────────

@mock_aws
def test_get_project_metrics_coverage(aws_env):
    """Test coverage metrics from PSP."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Projects",
        KeySchema=[{"AttributeName": "projectId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "projectId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Projects")
    table.put_item(Item={"projectId": "proj1", "name": "Project 1", "lastCoverage": 92})
    table.put_item(Item={"projectId": "proj2", "name": "Project 2", "lastCoverage": 88})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="psp", metric_type="coverage")

    assert result["metric"] == "coverage"
    assert len(result["data"]) == 2


@mock_aws
def test_get_project_metrics_pass_rate(aws_env):
    """Test pass rate metrics from PSP."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-TestRuns",
        KeySchema=[{"AttributeName": "runId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "runId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-TestRuns")
    table.put_item(Item={"runId": "r1", "status": "PASSED"})
    table.put_item(Item={"runId": "r2", "status": "PASSED"})
    table.put_item(Item={"runId": "r3", "status": "FAILED"})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="psp", metric_type="pass_rate")

    assert result["metric"] == "pass_rate"
    assert result["total_runs"] == 3
    assert result["passed"] == 2
    assert result["pass_rate"] == pytest.approx(66.7, abs=0.1)


@mock_aws
def test_get_project_metrics_pass_rate_empty(aws_env):
    """Test pass rate with no runs."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-TestRuns",
        KeySchema=[{"AttributeName": "runId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "runId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="psp", metric_type="pass_rate")
    assert result["pass_rate"] == 0


@mock_aws
def test_get_project_metrics_idea_counts(aws_env):
    """Test idea count metrics."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="IF-Ideas",
        KeySchema=[{"AttributeName": "ideaId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "ideaId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("IF-Ideas")
    table.put_item(Item={"ideaId": "1", "status": "submitted"})
    table.put_item(Item={"ideaId": "2", "status": "implemented"})
    table.put_item(Item={"ideaId": "3", "status": "submitted"})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="idea-fairy", metric_type="idea_counts")

    assert result["total"] == 3
    assert result["by_status"]["submitted"] == 2
    assert result["by_status"]["implemented"] == 1


@mock_aws
def test_get_project_metrics_idea_roi(aws_env):
    """Test idea ROI metrics."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="IF-Ideas",
        KeySchema=[{"AttributeName": "ideaId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "ideaId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("IF-Ideas")
    table.put_item(Item={"ideaId": "1", "status": "implemented", "impactScore": 80})
    table.put_item(Item={"ideaId": "2", "status": "implemented", "impactScore": 60})
    table.put_item(Item={"ideaId": "3", "status": "submitted", "impactScore": 40})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="idea-fairy", metric_type="idea_roi")

    assert result["implemented_count"] == 2
    assert result["total_impact_score"] == 140
    assert result["average_impact"] == 70.0


@mock_aws
def test_get_project_metrics_idea_roi_empty(aws_env):
    """Test idea ROI with no implemented ideas."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="IF-Ideas",
        KeySchema=[{"AttributeName": "ideaId", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "ideaId", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="idea-fairy", metric_type="idea_roi")
    assert result["average_impact"] == 0


@mock_aws
def test_get_project_metrics_findings_summary(aws_env):
    """Test findings summary metrics."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Findings",
        KeySchema=[
            {"AttributeName": "runId", "KeyType": "HASH"},
            {"AttributeName": "findingId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "runId", "AttributeType": "S"},
            {"AttributeName": "findingId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Findings")
    table.put_item(Item={"runId": "r1", "findingId": "f1", "severity": "CRITICAL"})
    table.put_item(Item={"runId": "r1", "findingId": "f2", "severity": "HIGH"})
    table.put_item(Item={"runId": "r1", "findingId": "f3", "severity": "CRITICAL"})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="psp", metric_type="findings_summary")

    assert result["total"] == 3
    assert result["by_severity"]["CRITICAL"] == 2
    assert result["by_severity"]["HIGH"] == 1


def test_get_project_metrics_unknown():
    """Test unknown metric type returns error."""
    from chat_agent.tools import get_project_metrics
    result = get_project_metrics(project_id="unknown", metric_type="bogus")
    assert "error" in result


# ── generate_chart_config ──────────────────────────────────────────────────

def test_generate_chart_config():
    """Test chart config generation."""
    from chat_agent.tools import generate_chart_config

    result = generate_chart_config(
        chart_type="bar",
        data=[{"name": "A", "value": 10}, {"name": "B", "value": 20}],
        title="Test Chart",
        x_key="name",
        y_key="value",
    )

    assert result["type"] == "chart"
    assert result["chartType"] == "bar"
    assert result["title"] == "Test Chart"
    assert len(result["data"]) == 2


def test_generate_chart_config_multi_series():
    """Test chart config with multiple y keys."""
    from chat_agent.tools import generate_chart_config

    result = generate_chart_config(
        chart_type="line",
        data=[{"name": "Jan", "a": 10, "b": 20}],
        title="Multi",
        x_key="name",
        y_key="a, b",
    )

    assert result["yKeys"] == ["a", "b"]
    assert len(result["colors"]) == 6


# ── get_recent_findings ────────────────────────────────────────────────────

@mock_aws
def test_get_recent_findings(aws_env):
    """Test findings retrieval with severity filter."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Findings",
        KeySchema=[
            {"AttributeName": "runId", "KeyType": "HASH"},
            {"AttributeName": "findingId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "runId", "AttributeType": "S"},
            {"AttributeName": "findingId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Findings")
    now = int(time.time())
    table.put_item(Item={"runId": "r1", "findingId": "f1", "severity": "CRITICAL", "createdAt": now - 100, "title": "Critical bug"})
    table.put_item(Item={"runId": "r1", "findingId": "f2", "severity": "LOW", "createdAt": now - 100, "title": "Minor issue"})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_recent_findings
    result = get_recent_findings(severity="CRITICAL", days=7)

    assert result["total"] == 1
    assert result["findings"][0]["severity"] == "CRITICAL"


@mock_aws
def test_get_recent_findings_project_filter(aws_env):
    """Test findings filtered by project ID."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Findings",
        KeySchema=[
            {"AttributeName": "runId", "KeyType": "HASH"},
            {"AttributeName": "findingId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "runId", "AttributeType": "S"},
            {"AttributeName": "findingId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Findings")
    now = int(time.time())
    table.put_item(Item={"runId": "r1", "findingId": "f1", "projectId": "proj1", "severity": "HIGH", "createdAt": now - 10})
    table.put_item(Item={"runId": "r1", "findingId": "f2", "projectId": "proj2", "severity": "HIGH", "createdAt": now - 10})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_recent_findings
    result = get_recent_findings(project_id="proj1", days=7)

    assert result["total"] == 1
    assert result["findings"][0]["projectId"] == "proj1"


@mock_aws
def test_get_recent_findings_old_findings_excluded(aws_env):
    """Test old findings are excluded by days filter."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Findings",
        KeySchema=[
            {"AttributeName": "runId", "KeyType": "HASH"},
            {"AttributeName": "findingId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "runId", "AttributeType": "S"},
            {"AttributeName": "findingId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Findings")
    now = int(time.time())
    table.put_item(Item={"runId": "r1", "findingId": "f1", "severity": "HIGH", "createdAt": now - (30 * 86400)})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_recent_findings
    result = get_recent_findings(days=7)
    assert result["total"] == 0


@mock_aws
def test_get_recent_findings_string_createdAt(aws_env):
    """Test findings with string createdAt that can't parse."""
    dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
    dynamodb.create_table(
        TableName="PSP-Findings",
        KeySchema=[
            {"AttributeName": "runId", "KeyType": "HASH"},
            {"AttributeName": "findingId", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "runId", "AttributeType": "S"},
            {"AttributeName": "findingId", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    table = dynamodb.Table("PSP-Findings")
    table.put_item(Item={"runId": "r1", "findingId": "f1", "severity": "HIGH", "createdAt": "not-a-number"})

    import shared.db
    shared.db._dynamodb = None

    from chat_agent.tools import get_recent_findings
    result = get_recent_findings(days=7)
    # String that can't convert skips the finding
    assert result["total"] == 0


# ── search_documents ───────────────────────────────────────────────────────

@mock_aws
@patch("chat_agent.tools.embed_text")
@patch("chat_agent.tools.load_all_vectors")
def test_search_documents_no_vectors(mock_load, mock_embed, aws_env):
    """Test search with no vectors returns empty."""
    mock_load.return_value = []

    from chat_agent.tools import search_documents
    result = search_documents(query="test query")

    assert result["results"] == []
    assert "No vectorized" in result["message"]


@mock_aws
@patch("chat_agent.tools.embed_text")
@patch("chat_agent.tools.load_all_vectors")
@patch("chat_agent.tools.query_documents")
def test_search_documents_with_results(mock_query_docs, mock_load, mock_embed, aws_env):
    """Test search with matching vectors."""
    mock_embed.return_value = [1.0, 0.0, 0.0]
    mock_load.return_value = [
        {"sourceId": "psp", "documentId": "d1", "embedding": [1.0, 0.0, 0.0]},
        {"sourceId": "psp", "documentId": "d2", "embedding": [0.0, 1.0, 0.0]},
    ]
    mock_query_docs.return_value = [
        {"documentId": "d1", "text": "Coverage report", "metadata": {"project": "psp"}},
    ]

    from chat_agent.tools import search_documents
    result = search_documents(query="coverage", limit=2)

    assert len(result["results"]) == 2
    assert result["results"][0]["score"] > result["results"][1]["score"]


@mock_aws
@patch("chat_agent.tools.embed_text")
@patch("chat_agent.tools.load_all_vectors")
def test_search_documents_with_source_filter(mock_load, mock_embed, aws_env):
    """Test search filters by source."""
    mock_embed.return_value = [1.0, 0.0]
    mock_load.return_value = []

    from chat_agent.tools import search_documents
    result = search_documents(query="test", sources=["psp", "idea-fairy"])

    # Should call load_all_vectors twice (once per source)
    assert mock_load.call_count == 2
