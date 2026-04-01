"""DynamoDB helper functions for Portfolio Intelligence."""

import time
import boto3
from boto3.dynamodb.conditions import Key

from shared.config import config

_dynamodb = None


def get_dynamodb():
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb", region_name=config.aws_region)
    return _dynamodb


def get_table(table_name: str):
    return get_dynamodb().Table(table_name)


def query_documents(source_id: str, limit: int = 100) -> list[dict]:
    """Query documents for a given source."""
    table = get_table(config.documents_table)
    response = table.query(
        KeyConditionExpression=Key("sourceId").eq(source_id),
        Limit=limit,
        ScanIndexForward=False,
    )
    return response.get("Items", [])


def get_config_value(key: str) -> dict | None:
    """Get a config value by key."""
    table = get_table(config.config_table)
    response = table.get_item(Key={"configKey": key})
    return response.get("Item")


def put_config_value(key: str, value: dict) -> None:
    """Put a config value."""
    table = get_table(config.config_table)
    table.put_item(Item={"configKey": key, **value})


def get_all_sources() -> list[dict]:
    """Get all data source definitions."""
    table = get_table(config.sources_table)
    response = table.scan()
    return response.get("Items", [])


def query_source_table(table_name: str, limit: int = 100, **kwargs) -> list[dict]:
    """Query a source project's DynamoDB table."""
    table = get_dynamodb().Table(table_name)
    if kwargs:
        response = table.query(Limit=limit, **kwargs)
    else:
        response = table.scan(Limit=limit)
    return response.get("Items", [])


def put_chat_message(session_id: str, message_id: str, role: str, content: str, output_data: dict | None = None):
    """Store a chat message."""
    table = get_table(config.chat_messages_table)
    item = {
        "sessionId": session_id,
        "messageId": message_id,
        "role": role,
        "content": content,
        "createdAt": int(time.time()),
        "expiresAt": int(time.time()) + (config.ttl_sessions_days * 86400),
    }
    if output_data:
        item["outputData"] = output_data
    table.put_item(Item=item)


def ensure_session(user_id: str, session_id: str, title: str = "New chat"):
    """Create or update a chat session."""
    table = get_table(config.chat_sessions_table)
    table.update_item(
        Key={"userId": user_id, "sessionId": session_id},
        UpdateExpression="SET title = if_not_exists(title, :t), createdAt = if_not_exists(createdAt, :c), updatedAt = :u, expiresAt = :e",
        ExpressionAttributeValues={
            ":t": title,
            ":c": int(time.time()),
            ":u": int(time.time()),
            ":e": int(time.time()) + (config.ttl_sessions_days * 86400),
        },
    )
