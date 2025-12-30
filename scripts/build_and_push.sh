#!/bin/bash

# Build and push Docker images to AWS ECR
# Usage: ./scripts/build_and_push.sh [region] [account-id]

set -e

REGION=${1:-us-east-1}
ACCOUNT_ID=${2:-$(aws sts get-caller-identity --query Account --output text)}
REGISTRY="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com"

PROJECT_NAME="crawlmaster"
API_REPO="${PROJECT_NAME}-api"
WORKER_REPO="${PROJECT_NAME}-worker"

echo "=== Building and pushing CrawlMaster Docker images ==="
echo "Region: $REGION"
echo "Account: $ACCOUNT_ID"
echo "Registry: $REGISTRY"

# Login to ECR
echo "Logging in to ECR..."
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $REGISTRY

# Create repositories if they don't exist
echo "Creating ECR repositories if needed..."
aws ecr describe-repositories --repository-names $API_REPO --region $REGION 2>/dev/null || \
    aws ecr create-repository --repository-name $API_REPO --region $REGION

aws ecr describe-repositories --repository-names $WORKER_REPO --region $REGION 2>/dev/null || \
    aws ecr create-repository --repository-name $WORKER_REPO --region $REGION

# Build images
echo "Building API image..."
docker build -t ${API_REPO}:latest -f Dockerfile.api .

echo "Building Worker image..."
docker build -t ${WORKER_REPO}:latest -f Dockerfile .

# Tag images
echo "Tagging images..."
docker tag ${API_REPO}:latest ${REGISTRY}/${API_REPO}:latest
docker tag ${WORKER_REPO}:latest ${REGISTRY}/${WORKER_REPO}:latest

# Add version tags
VERSION=$(git rev-parse --short HEAD 2>/dev/null || echo "latest")
docker tag ${API_REPO}:latest ${REGISTRY}/${API_REPO}:${VERSION}
docker tag ${WORKER_REPO}:latest ${REGISTRY}/${WORKER_REPO}:${VERSION}

# Push images
echo "Pushing API image..."
docker push ${REGISTRY}/${API_REPO}:latest
docker push ${REGISTRY}/${API_REPO}:${VERSION}

echo "Pushing Worker image..."
docker push ${REGISTRY}/${WORKER_REPO}:latest
docker push ${REGISTRY}/${WORKER_REPO}:${VERSION}

echo ""
echo "=== Build and push complete ==="
echo "API Image: ${REGISTRY}/${API_REPO}:${VERSION}"
echo "Worker Image: ${REGISTRY}/${WORKER_REPO}:${VERSION}"
