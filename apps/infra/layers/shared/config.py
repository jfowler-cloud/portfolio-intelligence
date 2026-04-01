"""Pydantic-settings configuration for the chat agent."""

from pydantic_settings import BaseSettings


class AppConfig(BaseSettings):
    """App configuration loaded from environment variables."""

    deployment_tier: str = "testing"
    bedrock_model_id: str = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
    aws_region: str = "us-east-1"
    documents_table: str = "PI-Documents"
    chat_sessions_table: str = "PI-ChatSessions"
    chat_messages_table: str = "PI-ChatMessages"
    ingestion_runs_table: str = "PI-IngestionRuns"
    config_table: str = "PI-Config"
    sources_table: str = "PI-Sources"
    vectors_bucket: str = ""
    embedding_model_id: str = "amazon.titan-embed-text-v2:0"
    ttl_documents_days: int = 180
    ttl_sessions_days: int = 90

    model_config = {"env_prefix": ""}


config = AppConfig()
