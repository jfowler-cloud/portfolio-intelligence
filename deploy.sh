#!/bin/bash
# deploy.sh — deploy portfolio-intelligence to AWS
# Usage: ./deploy.sh [testing|optimized|premium]

set -e

TIER=${1:-testing}

case $TIER in
  testing|optimized|premium)
    echo "Deploying portfolio-intelligence ($TIER tier)..."
    ;;
  *)
    echo "Usage: ./deploy.sh [testing|optimized|premium]"
    exit 1
    ;;
esac

cd apps/infra
DEPLOYMENT_TIER=$TIER npx cdk deploy --all --require-approval never
cd ../..

echo "Infrastructure deployed. Run ./deploy-frontend.sh to deploy the frontend."
