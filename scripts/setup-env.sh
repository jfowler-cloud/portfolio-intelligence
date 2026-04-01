#!/bin/bash
# setup-env.sh — populate apps/web/.env from CloudFormation outputs
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/../apps/web/.env.local"

extract_output() {
  local stack="$1" key="$2"
  aws cloudformation describe-stacks --stack-name "$stack" \
    --query "Stacks[0].Outputs[?OutputKey=='${key}'].OutputValue" --output text
}

echo "Fetching CloudFormation outputs..."

cat > "$ENV_FILE" <<EOF
VITE_AWS_REGION=${AWS_REGION:-us-east-1}
VITE_USER_POOL_ID=$(extract_output "PI-Auth" "UserPoolId")
VITE_USER_POOL_CLIENT_ID=$(extract_output "PI-Auth" "UserPoolClientId")
VITE_IDENTITY_POOL_ID=$(extract_output "PI-Auth" "IdentityPoolId")
VITE_CHAT_HANDLER_FN=$(extract_output "PI-Functions" "ChatHandlerFnName")
VITE_GET_SESSION_FN=$(extract_output "PI-Functions" "GetSessionFnName")
VITE_LIST_SESSIONS_FN=$(extract_output "PI-Functions" "ListSessionsFnName")
VITE_TRIGGER_INGESTION_FN=$(extract_output "PI-Functions" "TriggerIngestionFnName")
VITE_GET_CONFIG_FN=$(extract_output "PI-Functions" "GetConfigFnName")
VITE_UPDATE_CONFIG_FN=$(extract_output "PI-Functions" "UpdateConfigFnName")
EOF

echo "Wrote $ENV_FILE"
cat "$ENV_FILE"
