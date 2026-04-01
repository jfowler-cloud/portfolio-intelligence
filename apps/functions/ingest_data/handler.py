"""Ingest data from a single source project — embed and store documents."""

import json
import os
import random
import string
import time

import boto3
import botocore.config
from aws_lambda_powertools import Logger, Metrics, Tracer
from aws_lambda_powertools.metrics import MetricUnit

from adapters import build_documents, build_repo_documents, build_full_repo_documents

logger = Logger(service="portfolio-intelligence")
metrics = Metrics(namespace="PortfolioIntelligence")
tracer = Tracer(service="portfolio-intelligence")

_retry_config = botocore.config.Config(retries={"max_attempts": 3, "mode": "adaptive"})

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")
bedrock = boto3.client("bedrock-runtime", config=_retry_config)


def generate_ulid() -> str:
    """Generate a ULID-like ID (timestamp + random)."""
    ts = hex(int(time.time() * 1000))[2:]
    rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{ts}{rand}"


def embed_text(text: str) -> list[float]:
    """Generate embedding using Titan Embeddings v2."""
    response = bedrock.invoke_model(
        modelId=os.environ.get("EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0"),
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text[:8000]}),
    )
    result = json.loads(response["body"].read())
    return result["embedding"]


@tracer.capture_lambda_handler
@metrics.log_metrics
@logger.inject_lambda_context
def handler(event, context):
    """Process a single data source: read tables, build documents, embed, store."""
    source_id = event.get("sourceId", event.get("id", ""))
    source_name = event.get("name", source_id)
    tables_config = event.get("tables", [])
    repo_name = event.get("codecommitRepo", "")
    repo_files = event.get("repoFiles", [])
    repo_index_all = event.get("repoIndexAll", False)

    logger.info("Starting ingestion for source: %s (%s)", source_name, source_id)

    config_table = dynamodb.Table(os.environ["CONFIG_TABLE"])
    documents_table = dynamodb.Table(os.environ["DOCUMENTS_TABLE"])
    runs_table = dynamodb.Table(os.environ["INGESTION_RUNS_TABLE"])
    vectors_bucket = os.environ["VECTORS_BUCKET"]

    # Get last ingestion timestamp for incremental processing
    last_ingested_at = 0
    config_item = config_table.get_item(Key={"configKey": f"lastIngestedAt#{source_id}"}).get("Item")
    if config_item:
        last_ingested_at = int(config_item.get("value", 0))

    run_id = generate_ulid()
    start_time = time.time()

    # Build text documents from source tables
    documents = build_documents(source_id, tables_config, last_ingested_at)

    # Build documents from CodeCommit repo (always full re-ingest)
    if repo_name and repo_index_all:
        repo_docs = build_full_repo_documents(source_id, repo_name)
        documents.extend(repo_docs)
    elif repo_name and repo_files:
        repo_docs = build_repo_documents(source_id, repo_name, repo_files)
        documents.extend(repo_docs)

    if not documents:
        logger.info("No new documents for %s", source_id)
        return {"sourceId": source_id, "documentsIngested": 0, "runId": run_id}

    # Embed and store
    vectors_batch: list[dict] = []
    for doc in documents:
        doc_id = generate_ulid()
        embedding = embed_text(doc["text"])

        # Store document in DynamoDB
        ttl_docs_days = int(os.environ.get("TTL_DOCUMENTS_DAYS", "180"))
        documents_table.put_item(Item={
            "sourceId": source_id,
            "documentId": doc_id,
            "text": doc["text"],
            "metadata": doc.get("metadata", {}),
            "tableName": doc.get("tableName", ""),
            "createdAt": int(time.time()),
            "expiresAt": int(time.time()) + (ttl_docs_days * 86400),
        })

        vec_entry = {
            "sourceId": source_id,
            "documentId": doc_id,
            "embedding": embedding,
        }
        # Carry importance and fileType metadata into vectors for weighted search
        meta = doc.get("metadata", {})
        if meta.get("importance"):
            vec_entry["importance"] = meta["importance"]
        if meta.get("fileType"):
            vec_entry["fileType"] = meta["fileType"]
        vectors_batch.append(vec_entry)

    # Store vectors in S3
    batch_key = f"embeddings/{source_id}/{run_id}.json"
    s3.put_object(
        Bucket=vectors_bucket,
        Key=batch_key,
        Body=json.dumps(vectors_batch),
        ContentType="application/json",
    )

    # Update last ingested timestamp
    config_table.put_item(Item={
        "configKey": f"lastIngestedAt#{source_id}",
        "value": int(time.time()),
    })

    # Record ingestion run
    duration = round(time.time() - start_time, 2)
    from decimal import Decimal
    runs_table.put_item(Item={
        "runId": run_id,
        "sourceId": source_id,
        "sourceName": source_name,
        "documentsIngested": len(documents),
        "duration": Decimal(str(duration)),
        "status": "COMPLETED",
        "createdAt": int(time.time()),
        "expiresAt": int(time.time()) + (int(os.environ.get("TTL_SESSIONS_DAYS", "90")) * 86400),
    })

    metrics.add_metric(name="DocumentsIngested", value=len(documents), unit=MetricUnit.Count)
    logger.info("Ingested %d documents for %s in %ss", len(documents), source_id, duration)

    return {
        "sourceId": source_id,
        "documentsIngested": len(documents),
        "runId": run_id,
        "duration": duration,
    }
