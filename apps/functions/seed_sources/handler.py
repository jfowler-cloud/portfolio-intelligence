"""Seed sources — CDK custom resource that seeds PI-Sources from config.json."""

import json
import os

import boto3
from aws_lambda_powertools import Logger

logger = Logger(service="portfolio-intelligence")

dynamodb = boto3.resource("dynamodb")

# Data sources config (matches config.json dataSources)
DATA_SOURCES = [
    {
        "sourceId": "psp",
        "name": "Project Status Portal",
        "codecommitRepo": "project-status-portal",
        "repoIndexAll": True,
        "tables": [
            {"tableName": "PSP-Projects", "fields": ["projectId", "name", "lastRunStatus", "lastCoverage"], "singleton": False},
            {"tableName": "PSP-TestRuns", "fields": ["runId", "status", "createdAt", "summary"], "timeField": "createdAt"},
            {"tableName": "PSP-Findings", "fields": ["findingId", "projectId", "severity", "type", "title", "description"], "timeField": "createdAt"},
        ],
    },
    {
        "sourceId": "idea-fairy",
        "name": "Idea Fairy",
        "codecommitRepo": "idea-fairy",
        "repoIndexAll": True,
        "tables": [
            {"tableName": "IF-Ideas", "fields": ["ideaId", "title", "status", "priorityScore", "category", "impactScore"], "timeField": "createdAt"},
            {"tableName": "IF-LeadershipContext", "fields": ["contextId", "kpis", "initiatives"], "singleton": True},
            {"tableName": "IF-ScoringHistory", "fields": ["runId", "ideasScored", "triggeredBy"], "timeField": "createdAt"},
        ],
    },
    {
        "sourceId": "project-planner-ai",
        "name": "Project Planner AI",
        "codecommitRepo": "project-planner-ai",
        "repoIndexAll": True,
        "tables": [
            {"tableName": "project-planner-plans", "fields": ["planId", "questionnaire", "recommended", "review_findings"], "timeField": "created_at"},
        ],
    },
    {
        "sourceId": "scaffold-ai",
        "name": "Scaffold AI",
        "codecommitRepo": "scaffold-ai",
        "repoIndexAll": True,
        "tables": [
            {"tableName": "scaffold-ai-sessions", "fields": ["sessionId", "status", "projectName", "techStack"], "timeField": "createdAt"},
        ],
    },
    {
        "sourceId": "portfolio-intelligence",
        "name": "Portfolio Intelligence",
        "codecommitRepo": "portfolio-intelligence",
        "repoIndexAll": True,
        "tables": [],
    },
]


def handler(event, context):
    """CDK Custom Resource handler — seed data sources on Create/Update."""
    request_type = event.get("RequestType", "Create")
    logger.info("Seed sources: %s", request_type)

    if request_type == "Delete":
        return send_response(event, "SUCCESS", "Delete — no action needed")

    sources_table = dynamodb.Table(os.environ["SOURCES_TABLE"])

    seeded = 0
    for source in DATA_SOURCES:
        try:
            sources_table.put_item(
                Item=source,
                ConditionExpression="attribute_not_exists(sourceId)",
            )
            seeded += 1
            logger.info("Seeded source: %s", source["sourceId"])
        except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
            logger.info("Source already exists: %s", source["sourceId"])

    return send_response(event, "SUCCESS", f"Seeded {seeded} sources")


def send_response(event, status, reason):
    """Send CloudFormation custom resource response."""
    import urllib.request

    response_body = json.dumps({
        "Status": status,
        "Reason": reason,
        "PhysicalResourceId": event.get("PhysicalResourceId", event.get("LogicalResourceId", "seed-sources")),
        "StackId": event.get("StackId", ""),
        "RequestId": event.get("RequestId", ""),
        "LogicalResourceId": event.get("LogicalResourceId", ""),
    })

    response_url = event.get("ResponseURL")
    if response_url:
        req = urllib.request.Request(
            response_url,
            data=response_body.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="PUT",
        )
        urllib.request.urlopen(req)

    return {"status": status, "reason": reason}
