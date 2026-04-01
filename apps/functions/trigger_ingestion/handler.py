"""Trigger ingestion — prepare sources list for Step Functions fan-out, or start workflow manually."""

import json
import os

import boto3
from aws_lambda_powertools import Logger, Tracer

logger = Logger(service="portfolio-intelligence")
tracer = Tracer(service="portfolio-intelligence")

dynamodb = boto3.resource("dynamodb")


def _scan_all(table) -> list[dict]:
    """Scan a DynamoDB table with pagination."""
    items: list[dict] = []
    response = table.scan()
    items.extend(response.get("Items", []))
    while response.get("LastEvaluatedKey"):
        response = table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
        items.extend(response.get("Items", []))
    return items


@tracer.capture_lambda_handler
@logger.inject_lambda_context
def handler(event, context):
    """Two modes:
    1. Called by Step Functions: return list of sources for Map state.
    2. Called by admin (via Lambda invoke): start the ingestion workflow.
    """
    sources_table = dynamodb.Table(os.environ["SOURCES_TABLE"])

    # Parse body — handle both API Gateway and direct invocation formats
    body = {}
    if isinstance(event.get("body"), str):
        try:
            body = json.loads(event["body"])
        except (json.JSONDecodeError, TypeError):
            return {"statusCode": 400, "body": json.dumps({"error": "Invalid JSON body"})}
    elif isinstance(event, dict) and event.get("manual"):
        body = event

    if body.get("manual"):
        # Admin trigger: start the Step Functions workflow
        workflow_arn = os.environ.get("INGESTION_WORKFLOW_ARN", "")
        if not workflow_arn:
            logger.error("INGESTION_WORKFLOW_ARN not configured")
            return {"statusCode": 500, "body": json.dumps({"error": "INGESTION_WORKFLOW_ARN not configured"})}

        sfn = boto3.client("stepfunctions")
        sfn.start_execution(
            stateMachineArn=workflow_arn,
            input=json.dumps({"manual": True}),
        )
        logger.info("Manual ingestion workflow started")
        return {"statusCode": 200, "body": json.dumps({"message": "Ingestion workflow started"})}

    # Step Functions mode: return sources list for Map state
    sources = _scan_all(sources_table)

    source_list = []
    for s in sources:
        tables = s.get("tables", [])
        if isinstance(tables, str):
            try:
                tables = json.loads(tables)
            except (json.JSONDecodeError, TypeError):
                logger.warning("Invalid tables config for source %s, skipping", s.get("sourceId"))
                continue
        entry = {
            "sourceId": s["sourceId"],
            "id": s["sourceId"],
            "name": s.get("name", s["sourceId"]),
            "tables": tables,
        }
        # Pass through CodeCommit repo config for file ingestion
        if s.get("codecommitRepo"):
            entry["codecommitRepo"] = s["codecommitRepo"]
        # Full repo indexing takes priority over specific file list
        if s.get("repoIndexAll"):
            entry["repoIndexAll"] = True
        else:
            repo_files = s.get("repoFiles", [])
            if isinstance(repo_files, str):
                try:
                    repo_files = json.loads(repo_files)
                except (json.JSONDecodeError, TypeError):
                    repo_files = []
            if repo_files:
                entry["repoFiles"] = repo_files
        source_list.append(entry)

    return {"sources": source_list}
