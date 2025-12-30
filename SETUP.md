# CrawlMaster: Quick Start Guide

## Prerequisites

- Python 3.11+
- Docker & Docker Compose
- AWS CLI configured (for production deployment)
- Node.js 18+ (for AWS CDK)

## Local Development Setup

### 1. Install Dependencies

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install Python packages
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 2. Start Redis

```bash
docker run -d --name crawler-redis -p 6379:6379 redis:7-alpine
```

### 3. Run the API

```bash
uvicorn app.main:app --reload --port 8000
```

Visit http://localhost:8000/docs for interactive API documentation.

### 4. Run a Worker (in separate terminal)

```bash
python worker/crawler_worker.py
```

### Alternative: Use Docker Compose

```bash
docker-compose up
```

This starts:
- Redis on port 6379
- API on port 8000
- 2 worker instances

## Testing the API

### Submit a Crawl Job

```bash
curl -X POST http://localhost:8000/crawl/submit \
  -H "Content-Type: application/json" \
  -d '{
    "urls": ["https://example.com"],
    "max_depth": 2,
    "priority": 5
  }'
```

Response:
```json
{
  "job_id": "job-abc123",
  "status": "pending",
  "submitted_at": "2025-12-30T10:47:57Z",
  "urls_queued": 1,
  "estimated_pages": 100
}
```

### Check Job Status

```bash
curl http://localhost:8000/crawl/status/job-abc123
```

### Search Content

```bash
curl "http://localhost:8000/search?q=python&limit=10"
```

### Get Metrics

```bash
curl http://localhost:8000/metrics
```

## AWS Production Deployment

### 1. Install AWS CDK

```bash
npm install -g aws-cdk
cd infrastructure
pip install -r requirements.txt
```

### 2. Configure AWS

```bash
aws configure
# Enter your AWS credentials, region, etc.
```

### 3. Bootstrap CDK (first time only)

```bash
cd infrastructure
cdk bootstrap
```

### 4. Deploy Infrastructure

```bash
# Deploy all resources
cdk deploy

# Or use the helper script
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

This creates:
- VPC with public/private subnets
- SQS FIFO queues (main + DLQ)
- S3 bucket for crawled data
- ElastiCache Redis cluster
- OpenSearch domain
- ECS Fargate cluster
- Lambda function for indexing

### 5. Build and Push Docker Images

```bash
chmod +x scripts/build_and_push.sh
./scripts/build_and_push.sh us-east-1 YOUR_AWS_ACCOUNT_ID
```

### 6. Update ECS Task Definitions

After pushing images, update the ECS task definition in the AWS Console or via CDK to use the new image URIs.

## Configuration

All settings are in `config.yaml`:

```yaml
crawler_settings:
  concurrency_limit: 50       # Max parallel crawlers
  politeness_delay_ms: 1000   # Per-domain delay
  max_depth: 3                # Link depth to follow
  
infrastructure:
  use_spot_instances: true    # 70% cost savings
```

## Monitoring

### CloudWatch Dashboard

After deployment, a CloudWatch dashboard is created with:
- Crawl success vs failure rates
- Average latency per domain
- Queue depth metrics
- Active worker count

### View Logs

```bash
# API logs
aws logs tail /aws/ecs/crawlmaster-api --follow

# Worker logs
aws logs tail /aws/ecs/crawlmaster-worker --follow
```

## Troubleshooting

### Redis Connection Issues

```bash
# Check Redis is running
docker ps | grep redis

# Test connection
redis-cli -h localhost -p 6379 ping
```

### Worker Not Processing URLs

1. Check SQS queue has messages:
   ```bash
   aws sqs get-queue-attributes \
     --queue-url YOUR_QUEUE_URL \
     --attribute-names ApproximateNumberOfMessages
   ```

2. Check worker logs for errors
3. Verify Redis rate limiter is working

### Playwright Issues

```bash
# Reinstall browsers
playwright install --force chromium

# Check browser installation
playwright install-deps
```

## Cost Optimization

- **Spot Instances**: Enable `use_spot_instances: true` for 70% savings
- **Auto-Scaling**: Workers scale down to 0 when queue is empty
- **S3 Lifecycle**: Data transitions to Glacier after 90 days
- **Single NAT Gateway**: Shared across AZs

## Security

- Workers run in private subnets
- OpenSearch uses VPC endpoints
- HTTPS enforced for all services
- Encryption at rest for S3 and OpenSearch
- IAM roles with least privilege

## Performance Tuning

### Increase Concurrency

```yaml
crawler_settings:
  concurrency_limit: 100  # More parallel workers
```

### Adjust Politeness

```yaml
crawler_settings:
  politeness_delay_ms: 500  # Faster crawling (be careful!)
```

### Scale Workers

```bash
# Update desired count
aws ecs update-service \
  --cluster crawlmaster-workers \
  --service worker-service \
  --desired-count 10
```

## Advanced Features

### Custom User Agents

Edit `config.yaml`:
```yaml
crawler_settings:
  user_agent: "MyBot/1.0 (+https://mysite.com/bot)"
```

### Domain-Specific Rules

Modify `worker/fetcher.py` to implement custom crawling rules per domain.

### Retry Strategy

The DLQ handler in `app/services/observability.py` analyzes failures:
- 429 (Rate Limit) → Retry with backoff
- 403/401 (Forbidden) → Rotate User-Agent
- 5xx (Server Error) → Retry once
- 404 (Not Found) → Discard

## Cleanup

### Stop Local Services

```bash
docker-compose down
docker stop crawler-redis
```

### Destroy AWS Infrastructure

```bash
cd infrastructure
cdk destroy
```

**Warning**: This deletes all crawled data. Export important data first!

## Support

For issues or questions:
1. Check CloudWatch logs
2. Review [README.md](README.md)
3. Inspect DLQ for failed URLs

## License

MIT
