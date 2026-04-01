"""Titan Embeddings v2 client, cosine similarity, S3 vector operations."""

import json
import logging
import math

import boto3
from botocore.config import Config as BotoConfig

from shared.config import config

logger = logging.getLogger(__name__)

_bedrock = None
_s3 = None

_retry_config = BotoConfig(
    retries={"max_attempts": 3, "mode": "adaptive"},
)


def get_bedrock():
    global _bedrock
    if _bedrock is None:
        _bedrock = boto3.client("bedrock-runtime", region_name=config.aws_region, config=_retry_config)
    return _bedrock


def get_s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", region_name=config.aws_region, config=_retry_config)
    return _s3


def embed_text(text: str) -> list[float]:
    """Generate embedding vector using Titan Embeddings v2."""
    response = get_bedrock().invoke_model(
        modelId=config.embedding_model_id,
        contentType="application/json",
        accept="application/json",
        body=json.dumps({"inputText": text[:8000]}),
    )
    result = json.loads(response["body"].read())
    return result["embedding"]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed multiple texts."""
    return [embed_text(t) for t in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def store_vectors(source_id: str, batch_id: str, vectors: list[dict]) -> None:
    """Store embedding vectors to S3."""
    key = f"embeddings/{source_id}/{batch_id}.json"
    get_s3().put_object(
        Bucket=config.vectors_bucket,
        Key=key,
        Body=json.dumps(vectors),
        ContentType="application/json",
    )


def load_all_vectors(source_id: str | None = None) -> list[dict]:
    """Load all embedding vectors from S3, optionally filtered by source."""
    s3 = get_s3()
    prefix = f"embeddings/{source_id}/" if source_id else "embeddings/"

    all_vectors: list[dict] = []
    load_errors = 0
    paginator = s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=config.vectors_bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            try:
                response = s3.get_object(Bucket=config.vectors_bucket, Key=obj["Key"])
                batch = json.loads(response["Body"].read())
                all_vectors.extend(batch)
            except (json.JSONDecodeError, KeyError) as e:
                load_errors += 1
                logger.warning("Failed to load vectors from %s: %s", obj["Key"], e)
                continue

    if load_errors:
        logger.error("Vector loading completed with %d errors out of total batches", load_errors)

    return all_vectors


IMPORTANCE_BOOST = {"high": 0.08, "medium": 0.03, "standard": 0.0}


def search_similar(
    query_embedding: list[float],
    vectors: list[dict],
    top_k: int = 5,
    file_type: str | None = None,
) -> list[dict]:
    """Find top-k most similar documents by cosine similarity.

    Args:
        query_embedding: Query vector.
        vectors: List of vector dicts with 'embedding' and optional metadata.
        top_k: Number of results to return.
        file_type: Optional filter — only return docs matching this fileType
                   (e.g., "documentation", "python", "frontend", "config").
    """
    scored = []
    for vec in vectors:
        embedding = vec.get("embedding")
        if not embedding:
            continue

        # Apply file_type filter if specified
        if file_type and vec.get("fileType", "") != file_type:
            continue

        score = cosine_similarity(query_embedding, embedding)

        # Boost high-importance files (CLAUDE.md, README.md) so they rank above random source files
        importance = vec.get("importance", "standard")
        score += IMPORTANCE_BOOST.get(importance, 0.0)

        scored.append({**vec, "score": score})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
