#!/bin/bash

# Run CrawlMaster locally for development
# Usage: ./scripts/run_local.sh

set -e

echo "=== Starting CrawlMaster locally ==="

# Check if Redis is running
if ! docker ps | grep -q redis; then
    echo "Starting Redis..."
    docker run -d --name crawler-redis -p 6379:6379 redis:7-alpine
fi

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Install Playwright browsers
echo "Installing Playwright browsers..."
playwright install chromium

# Start API in background
echo "Starting API server..."
uvicorn app.main:app --reload --port 8000 &
API_PID=$!

# Wait a bit for API to start
sleep 3

echo ""
echo "=== CrawlMaster running locally ==="
echo "API: http://localhost:8000"
echo "API Docs: http://localhost:8000/docs"
echo "Redis: localhost:6379"
echo ""
echo "To run a worker: python worker/crawler_worker.py"
echo ""
echo "Press Ctrl+C to stop"

# Wait for interrupt
trap "kill $API_PID; docker stop crawler-redis; exit" INT
wait $API_PID
