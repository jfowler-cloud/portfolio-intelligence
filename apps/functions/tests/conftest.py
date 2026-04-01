"""Shared test configuration."""

import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Disable Lambda Powertools tracing in tests
os.environ["POWERTOOLS_TRACE_DISABLED"] = "1"
os.environ["POWERTOOLS_METRICS_NAMESPACE"] = "PortfolioIntelligence"

# Add each Lambda handler directory to sys.path so relative imports work
# (e.g. `from adapters import build_documents` in ingest_data/handler.py)
_functions_dir = Path(__file__).resolve().parent.parent
for handler_dir in _functions_dir.iterdir():
    if handler_dir.is_dir() and handler_dir.name not in ("tests", "__pycache__", ".venv"):
        if str(handler_dir) not in sys.path:
            sys.path.insert(0, str(handler_dir))


@pytest.fixture
def lambda_context():
    """Create a mock Lambda context."""
    context = MagicMock()
    context.function_name = "test-function"
    context.memory_limit_in_mb = 128
    context.invoked_function_arn = "arn:aws:lambda:us-east-1:123456789012:function:test"
    context.aws_request_id = "test-request-id"
    return context
