#!/bin/bash
# dev.sh — start portfolio-intelligence locally
# Frontend: http://localhost:3000

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

case "${1:-web}" in
  web)
    cd apps/web
    if [[ ! -d "node_modules" ]]; then
      echo "Installing frontend dependencies..."
      pnpm install
    fi
    pnpm dev
    ;;
  all)
    echo "Running all tests..."
    echo ""
    echo "=== Agent tests ==="
    cd apps/agents && uv run pytest tests/ -v
    cd "$SCRIPT_DIR"
    echo ""
    echo "=== Function tests ==="
    cd apps/functions && uv run pytest tests/ -v
    cd "$SCRIPT_DIR"
    echo ""
    echo "=== Frontend tests ==="
    cd apps/web && npm run test:coverage
    cd "$SCRIPT_DIR"
    echo ""
    echo "=== CDK tests ==="
    cd apps/infra && npm test
    cd "$SCRIPT_DIR"
    echo ""
    echo "All tests complete."
    ;;
  *)
    echo "Usage: ./dev.sh [web|all]"
    exit 1
    ;;
esac
