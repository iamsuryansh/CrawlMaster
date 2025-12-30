#!/bin/bash

# Test the CrawlMaster API
# Usage: ./scripts/test_api.sh

set -e

API_URL=${1:-http://localhost:8000}

echo "=== Testing CrawlMaster API ==="
echo "API URL: $API_URL"
echo ""

# Health check
echo "1. Health check..."
curl -s $API_URL/ | jq .

echo ""

# Submit crawl job
echo "2. Submitting crawl job..."
JOB_RESPONSE=$(curl -s -X POST $API_URL/crawl/submit \
    -H "Content-Type: application/json" \
    -d '{
        "urls": ["https://example.com"],
        "max_depth": 2,
        "priority": 5
    }')

echo $JOB_RESPONSE | jq .
JOB_ID=$(echo $JOB_RESPONSE | jq -r '.job_id')

echo ""

# Get job status
echo "3. Getting job status..."
curl -s $API_URL/crawl/status/$JOB_ID | jq .

echo ""

# Get metrics
echo "4. Getting system metrics..."
curl -s $API_URL/metrics | jq .

echo ""

# Search
echo "5. Searching content..."
curl -s "$API_URL/search?q=example&limit=5" | jq .

echo ""
echo "=== API tests complete ==="
