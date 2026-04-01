#!/bin/bash
# deploy-frontend.sh — build frontend and deploy to CloudFront
# Usage: ./deploy-frontend.sh
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Getting deployment info from CloudFormation..."
HOSTING_BUCKET=$(aws cloudformation describe-stacks --stack-name PI-Database \
  --query "Stacks[0].Outputs[?OutputKey=='HostingBucketName'].OutputValue" --output text)
DISTRIBUTION_DOMAIN=$(aws cloudformation describe-stacks --stack-name PI-Database \
  --query "Stacks[0].Outputs[?OutputKey=='DistributionDomain'].OutputValue" --output text)
DISTRIBUTION_ID=$(aws cloudfront list-distributions \
  --query "DistributionList.Items[?DomainName=='${DISTRIBUTION_DOMAIN}'].Id" --output text)

if [ -z "$HOSTING_BUCKET" ] || [ "$HOSTING_BUCKET" = "None" ]; then
  echo "PI-Database stack not found. Deploy infra first: cd apps/infra && npx cdk deploy --all"
  exit 1
fi

echo "Populating frontend env vars from CloudFormation outputs..."
extract_output() {
  local stack="$1" key="$2"
  aws cloudformation describe-stacks --stack-name "$stack" \
    --query "Stacks[0].Outputs[?OutputKey=='${key}'].OutputValue" --output text
}

export VITE_AWS_REGION="${AWS_REGION:-us-east-1}"
export VITE_USER_POOL_ID=$(extract_output "PI-Auth" "UserPoolId")
export VITE_USER_POOL_CLIENT_ID=$(extract_output "PI-Auth" "UserPoolClientId")
export VITE_IDENTITY_POOL_ID=$(extract_output "PI-Auth" "IdentityPoolId")
export VITE_CHAT_HANDLER_FN=$(extract_output "PI-Functions" "ChatHandlerFnName")
export VITE_GET_SESSION_FN=$(extract_output "PI-Functions" "GetSessionFnName")
export VITE_LIST_SESSIONS_FN=$(extract_output "PI-Functions" "ListSessionsFnName")
export VITE_TRIGGER_INGESTION_FN=$(extract_output "PI-Functions" "TriggerIngestionFnName")
export VITE_GET_CONFIG_FN=$(extract_output "PI-Functions" "GetConfigFnName")
export VITE_UPDATE_CONFIG_FN=$(extract_output "PI-Functions" "UpdateConfigFnName")

echo "  User Pool:    $VITE_USER_POOL_ID"
echo "  Client ID:    $VITE_USER_POOL_CLIENT_ID"
echo "  Identity Pool: $VITE_IDENTITY_POOL_ID"
echo "  Chat Handler: $VITE_CHAT_HANDLER_FN"

echo "Building frontend..."
cd "$SCRIPT_DIR/apps/web"
rm -f .env.local

if [ -f "$SCRIPT_DIR/pnpm-lock.yaml" ]; then
  cd "$SCRIPT_DIR" && pnpm install --frozen-lockfile --quiet
  cd "$SCRIPT_DIR/apps/web"
  pnpm run build
else
  npm ci --quiet
  npm run build
fi

echo "Uploading to S3: $HOSTING_BUCKET"
aws s3 sync dist s3://$HOSTING_BUCKET --delete

echo "Invalidating CloudFront cache..."
aws cloudfront create-invalidation --distribution-id $DISTRIBUTION_ID --paths "/*" > /dev/null

echo "Deployment complete!"
echo "https://$DISTRIBUTION_DOMAIN"
