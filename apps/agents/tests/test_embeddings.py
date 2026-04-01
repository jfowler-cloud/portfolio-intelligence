"""Tests for embedding helpers."""

import json
import os
import pytest
from unittest.mock import patch, MagicMock


def test_cosine_similarity_identical():
    """Test cosine similarity of identical vectors is 1.0."""
    from shared.embeddings import cosine_similarity

    vec = [1.0, 2.0, 3.0]
    assert abs(cosine_similarity(vec, vec) - 1.0) < 1e-6


def test_cosine_similarity_orthogonal():
    """Test cosine similarity of orthogonal vectors is 0.0."""
    from shared.embeddings import cosine_similarity

    a = [1.0, 0.0]
    b = [0.0, 1.0]
    assert abs(cosine_similarity(a, b)) < 1e-6


def test_cosine_similarity_zero_vector():
    """Test cosine similarity with zero vector returns 0."""
    from shared.embeddings import cosine_similarity

    a = [1.0, 2.0]
    b = [0.0, 0.0]
    assert cosine_similarity(a, b) == 0.0


def test_cosine_similarity_opposite():
    """Test cosine similarity of opposite vectors is -1.0."""
    from shared.embeddings import cosine_similarity

    a = [1.0, 0.0]
    b = [-1.0, 0.0]
    assert abs(cosine_similarity(a, b) - (-1.0)) < 1e-6


def test_search_similar():
    """Test search_similar returns top-k results."""
    from shared.embeddings import search_similar

    query = [1.0, 0.0, 0.0]
    vectors = [
        {"documentId": "a", "embedding": [1.0, 0.0, 0.0]},  # identical
        {"documentId": "b", "embedding": [0.0, 1.0, 0.0]},  # orthogonal
        {"documentId": "c", "embedding": [0.9, 0.1, 0.0]},  # close
    ]

    results = search_similar(query, vectors, top_k=2)

    assert len(results) == 2
    assert results[0]["documentId"] == "a"
    assert results[1]["documentId"] == "c"


def test_search_similar_missing_embedding():
    """Test search_similar skips vectors without embedding."""
    from shared.embeddings import search_similar

    query = [1.0, 0.0]
    vectors = [
        {"documentId": "a", "embedding": [1.0, 0.0]},
        {"documentId": "b"},  # missing embedding
        {"documentId": "c", "embedding": None},  # None embedding
    ]

    results = search_similar(query, vectors, top_k=5)
    assert len(results) == 1
    assert results[0]["documentId"] == "a"


@patch("shared.embeddings.get_bedrock")
def test_embed_text(mock_bedrock):
    """Test embed_text calls Bedrock and returns embedding."""
    mock_client = MagicMock()
    mock_response = {
        "body": MagicMock(read=lambda: json.dumps({"embedding": [0.1, 0.2, 0.3]}).encode())
    }
    mock_client.invoke_model.return_value = mock_response
    mock_bedrock.return_value = mock_client

    from shared.embeddings import embed_text

    result = embed_text("test text")

    assert result == [0.1, 0.2, 0.3]
    mock_client.invoke_model.assert_called_once()


@patch("shared.embeddings.get_bedrock")
def test_embed_text_truncates_long_input(mock_bedrock):
    """Test embed_text truncates text to 8000 chars."""
    mock_client = MagicMock()
    mock_response = {
        "body": MagicMock(read=lambda: json.dumps({"embedding": [0.1]}).encode())
    }
    mock_client.invoke_model.return_value = mock_response
    mock_bedrock.return_value = mock_client

    from shared.embeddings import embed_text

    long_text = "x" * 10000
    embed_text(long_text)

    call_body = json.loads(mock_client.invoke_model.call_args[1]["body"])
    assert len(call_body["inputText"]) == 8000


@patch("shared.embeddings.get_bedrock")
def test_embed_texts(mock_bedrock):
    """Test embed_texts embeds multiple texts."""
    mock_client = MagicMock()
    call_count = 0

    def mock_invoke(**kwargs):
        nonlocal call_count
        call_count += 1
        return {"body": MagicMock(read=lambda: json.dumps({"embedding": [float(call_count)]}).encode())}

    mock_client.invoke_model.side_effect = mock_invoke
    mock_bedrock.return_value = mock_client

    from shared.embeddings import embed_texts
    results = embed_texts(["hello", "world"])

    assert len(results) == 2
    assert mock_client.invoke_model.call_count == 2


@patch("shared.embeddings.get_s3")
@patch("shared.embeddings.config")
def test_store_vectors(mock_config, mock_s3):
    """Test storing vectors to S3."""
    mock_client = MagicMock()
    mock_s3.return_value = mock_client
    mock_config.vectors_bucket = "test-bucket"

    from shared.embeddings import store_vectors
    store_vectors("psp", "batch123", [{"embedding": [0.1]}])

    mock_client.put_object.assert_called_once()
    call_kwargs = mock_client.put_object.call_args[1]
    assert call_kwargs["Bucket"] == "test-bucket"
    assert "embeddings/psp/batch123.json" in call_kwargs["Key"]


@patch("shared.embeddings.get_s3")
@patch("shared.embeddings.config")
def test_load_all_vectors(mock_config, mock_s3):
    """Test loading all vectors from S3."""
    mock_client = MagicMock()
    mock_config.vectors_bucket = "test-bucket"

    mock_paginator = MagicMock()
    mock_paginator.paginate.return_value = [
        {"Contents": [{"Key": "embeddings/psp/batch1.json"}]},
    ]
    mock_client.get_paginator.return_value = mock_paginator

    vectors_data = [{"sourceId": "psp", "documentId": "d1", "embedding": [0.1, 0.2]}]
    mock_client.get_object.return_value = {
        "Body": MagicMock(read=lambda: json.dumps(vectors_data).encode()),
    }
    mock_s3.return_value = mock_client

    from shared.embeddings import load_all_vectors
    result = load_all_vectors("psp")

    assert len(result) == 1
    assert result[0]["sourceId"] == "psp"


@patch("shared.embeddings.get_s3")
@patch("shared.embeddings.config")
def test_load_all_vectors_no_source_filter(mock_config, mock_s3):
    """Test loading all vectors without source filter."""
    mock_client = MagicMock()
    mock_config.vectors_bucket = "test-bucket"
    mock_paginator = MagicMock()
    mock_paginator.paginate.return_value = [{"Contents": []}]
    mock_client.get_paginator.return_value = mock_paginator
    mock_s3.return_value = mock_client

    from shared.embeddings import load_all_vectors
    result = load_all_vectors()  # no source filter

    assert result == []
    mock_paginator.paginate.assert_called_once()
    call_kwargs = mock_paginator.paginate.call_args[1]
    assert call_kwargs["Prefix"] == "embeddings/"


@patch("shared.embeddings.get_s3")
@patch("shared.embeddings.config")
def test_load_all_vectors_handles_corrupt_json(mock_config, mock_s3):
    """Test load_all_vectors skips corrupt JSON files."""
    mock_client = MagicMock()
    mock_config.vectors_bucket = "test-bucket"
    mock_paginator = MagicMock()
    mock_paginator.paginate.return_value = [
        {"Contents": [{"Key": "embeddings/psp/bad.json"}, {"Key": "embeddings/psp/good.json"}]},
    ]
    mock_client.get_paginator.return_value = mock_paginator

    call_count = 0

    def mock_get_object(**kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return {"Body": MagicMock(read=lambda: b"not valid json")}
        return {"Body": MagicMock(read=lambda: json.dumps([{"embedding": [0.1]}]).encode())}

    mock_client.get_object.side_effect = mock_get_object
    mock_s3.return_value = mock_client

    from shared.embeddings import load_all_vectors
    result = load_all_vectors("psp")

    assert len(result) == 1


def test_get_bedrock_lazy_init():
    """Test get_bedrock creates client lazily."""
    import shared.embeddings
    shared.embeddings._bedrock = None

    with patch("shared.embeddings.boto3.client") as mock_boto:
        mock_boto.return_value = MagicMock()
        client1 = shared.embeddings.get_bedrock()
        client2 = shared.embeddings.get_bedrock()

        # Should only create once (lazy)
        mock_boto.assert_called_once()
        assert client1 is client2

    shared.embeddings._bedrock = None  # cleanup


def test_get_s3_lazy_init():
    """Test get_s3 creates client lazily."""
    import shared.embeddings
    shared.embeddings._s3 = None

    with patch("shared.embeddings.boto3.client") as mock_boto:
        mock_boto.return_value = MagicMock()
        client1 = shared.embeddings.get_s3()
        client2 = shared.embeddings.get_s3()

        mock_boto.assert_called_once()
        assert client1 is client2

    shared.embeddings._s3 = None  # cleanup
