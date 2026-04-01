"""Shared test configuration for agents."""

import os
import sys
from pathlib import Path

import pytest

# Disable Lambda Powertools tracing in tests
os.environ["POWERTOOLS_TRACE_DISABLED"] = "1"

# Add agent module directories to sys.path so relative imports work
# (e.g. `from tools import ...` in chat_agent/agent.py, `from config import ...` in chat_agent/tools.py)
_agents_dir = Path(__file__).resolve().parent.parent
for subdir in ("chat_agent", "shared"):
    p = str(_agents_dir / subdir)
    if p not in sys.path:
        sys.path.insert(0, p)
