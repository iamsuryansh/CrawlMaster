#!/bin/bash

# Deploy CrawlMaster infrastructure using AWS CDK
# Usage: ./scripts/deploy.sh [environment]

set -e

ENVIRONMENT=${1:-dev}

echo "=== Deploying CrawlMaster to ${ENVIRONMENT} ==="

# Change to infrastructure directory
cd infrastructure

# Bootstrap CDK (only needed once per account/region)
echo "Bootstrapping CDK..."
cdk bootstrap

# Synth to verify
echo "Synthesizing CloudFormation template..."
cdk synth

# Deploy
echo "Deploying stack..."
cdk deploy --require-approval never

echo ""
echo "=== Deployment complete ==="
echo ""
echo "Next steps:"
echo "1. Build and push Docker images: ./scripts/build_and_push.sh"
echo "2. Update ECS task definitions with new image URIs"
echo "3. Monitor deployment in CloudWatch"
