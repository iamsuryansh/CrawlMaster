# CrawlMaster Project Structure

## Complete File Tree

```
crawler/
├── README.md                          # Project overview and quick start
├── SETUP.md                           # Detailed setup and deployment guide
├── config.yaml                        # System configuration (THE source of truth)
├── requirements.txt                   # Python dependencies
├── .gitignore                         # Git ignore rules
├── dev_utils.py                       # Development testing utilities
│
├── app/                               # FastAPI Control Plane
│   ├── __init__.py
│   ├── main.py                        # FastAPI application entry point
│   ├── config.py                      # Configuration loader
│   ├── models.py                      # Pydantic data models
│   │
│   └── services/                      # Business logic services
│       ├── __init__.py
│       ├── url_manager.py             # SQS queue management
│       ├── job_tracker.py             # Redis job tracking
│       ├── search_service.py          # OpenSearch interface
│       ├── s3_storage.py              # S3 storage operations
│       └── observability.py           # CloudWatch metrics & DLQ handler
│
├── worker/                            # Distributed Crawler Workers
│   ├── __init__.py
│   ├── crawler_worker.py              # Main worker process (SQS consumer)
│   ├── fetcher.py                     # Playwright/HTTPX page fetcher
│   └── rate_limiter.py                # Redis-based rate limiting & deduplication
│
├── infrastructure/                    # AWS CDK Infrastructure as Code
│   ├── app.py                         # CDK application entry point
│   ├── cdk.json                       # CDK configuration
│   │
│   └── stacks/
│       ├── __init__.py
│       └── crawler_stack.py           # Main CloudFormation stack
│                                      #   - VPC, SQS, S3, ECS, Redis, OpenSearch
│
├── lambda/                            # AWS Lambda Functions
│   └── indexer_lambda.py              # S3 → OpenSearch indexing pipeline
│
├── scripts/                           # Deployment & utility scripts
│   ├── build_and_push.sh              # Build Docker images → push to ECR
│   ├── deploy.sh                      # Deploy CDK infrastructure
│   ├── run_local.sh                   # Run locally for development
│   └── test_api.sh                    # Test API endpoints
│
├── Dockerfile                         # Worker container image
├── Dockerfile.api                     # API container image
└── docker-compose.yml                 # Local development environment
```

## Key Components Explained

### 1. Configuration (`config.yaml`)

**Single source of truth** for all system settings:
- Crawler behavior (concurrency, politeness, depth)
- Infrastructure specs (VPC, spot instances)
- AWS resource names
- Redis/monitoring settings

### 2. FastAPI Control Plane (`app/`)

**RESTful API** for:
- Submitting crawl jobs
- Checking job status
- Searching indexed content
- System metrics

**Key Files:**
- `main.py`: FastAPI routes and lifecycle
- `services/url_manager.py`: Validates URLs → enqueues to SQS FIFO
- `services/job_tracker.py`: Tracks job progress in Redis
- `services/observability.py`: CloudWatch metrics & DLQ analysis

### 3. Distributed Workers (`worker/`)

**Async crawlers** that:
1. Long-poll SQS for URLs
2. Check Redis for rate limits (politeness delay per domain)
3. Fetch pages with Playwright (JS rendering) or HTTPX
4. Extract links → enqueue to SQS (up to max_depth)
5. Upload content to S3

**Key Files:**
- `crawler_worker.py`: Main event loop
- `fetcher.py`: Page fetching & link extraction
- `rate_limiter.py`: Domain-level rate limiting & URL deduplication

### 4. AWS Infrastructure (`infrastructure/`)

**CDK Stack creates:**

| Resource | Purpose |
|----------|---------|
| VPC | Private/public subnets, NAT gateway |
| SQS FIFO | Main queue + DLQ for failed URLs |
| S3 Bucket | Data lake with lifecycle policies |
| ElastiCache Redis | Rate limiting & deduplication |
| OpenSearch | Full-text search index |
| ECS Fargate | Auto-scaling worker containers |
| Lambda | S3 upload → OpenSearch indexing |
| CloudWatch | Logs, metrics, dashboards |

**Auto-scaling:** Workers scale based on SQS queue depth (0 → 50 tasks).

### 5. Lambda Indexer (`lambda/`)

**Event-driven pipeline:**
1. Triggered by S3 upload (new crawled page)
2. Extracts text & metadata
3. Indexes to OpenSearch for full-text search

### 6. Deployment Scripts (`scripts/`)

| Script | Purpose |
|--------|---------|
| `run_local.sh` | Start Redis + API + worker locally |
| `test_api.sh` | Test all API endpoints |
| `build_and_push.sh` | Build Docker images → AWS ECR |
| `deploy.sh` | Deploy CDK infrastructure to AWS |

## Data Flow Architecture

```
User
  │
  ▼
┌──────────────┐
│ FastAPI API  │ POST /crawl/submit
│ (Port 8000)  │
└──────┬───────┘
       │
       ▼
┌──────────────┐     ┌───────────────┐
│  URL Manager │────►│  SQS FIFO     │
│  + Redis     │     │  Queue        │
│  Dedup       │     └───────┬───────┘
└──────────────┘             │
                             │ Long-poll (20s)
                             ▼
                    ┌────────────────┐
                    │ ECS Fargate    │
                    │ Workers (0-50) │
                    └────┬───────────┘
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        ▼                ▼                ▼
┌─────────────┐   ┌───────────┐   ┌──────────┐
│ Redis Rate  │   │ Playwright│   │   S3     │
│ Limiter     │   │ Fetcher   │   │  Upload  │
└─────────────┘   └───────────┘   └────┬─────┘
                                       │
                                       │ S3 Event
                                       ▼
                              ┌─────────────────┐
                              │ Lambda Indexer  │
                              └────────┬────────┘
                                       │
                                       ▼
                              ┌─────────────────┐
                              │  OpenSearch     │
                              │  (Full-text)    │
                              └─────────────────┘
```

## API Endpoints

### POST `/crawl/submit`
Submit URLs for crawling
```json
{
  "urls": ["https://example.com"],
  "max_depth": 2,
  "priority": 5
}
```

### GET `/crawl/status/{job_id}`
Get job progress
```json
{
  "job_id": "job-abc123",
  "status": "running",
  "progress": {
    "urls_crawled": 150,
    "urls_failed": 5,
    "success_rate": 96.77
  }
}
```

### GET `/search?q=query`
Search indexed content
```json
{
  "total": 42,
  "results": [
    {
      "url": "https://example.com/page",
      "title": "Page Title",
      "content_text": "...",
      "score": 0.95
    }
  ]
}
```

### GET `/metrics`
System metrics
```json
{
  "total_jobs": 10,
  "active_jobs": 2,
  "queue_depth": 523,
  "dlq_depth": 3
}
```

## Development Workflow

### 1. Local Testing
```bash
# Start dependencies
docker run -d -p 6379:6379 redis:7-alpine

# Run API
uvicorn app.main:app --reload

# Run worker
python worker/crawler_worker.py

# Test components
python dev_utils.py test
```

### 2. AWS Deployment
```bash
# Deploy infrastructure
cd infrastructure && cdk deploy

# Build & push images
./scripts/build_and_push.sh

# Monitor
aws logs tail /aws/ecs/crawlmaster-worker --follow
```

## Configuration Examples

### High-Speed Crawling
```yaml
crawler_settings:
  concurrency_limit: 100
  politeness_delay_ms: 500
  max_depth: 5
```

### Polite/Conservative
```yaml
crawler_settings:
  concurrency_limit: 10
  politeness_delay_ms: 2000
  max_depth: 2
```

### Cost-Optimized
```yaml
infrastructure:
  use_spot_instances: true  # 70% savings
  
crawler_settings:
  concurrency_limit: 20     # Lower parallelism
```

## Monitoring Checklist

- [ ] CloudWatch dashboard shows success rate > 95%
- [ ] Average latency < 2 seconds per page
- [ ] Queue depth trending down (workers keeping up)
- [ ] DLQ has < 1% of total messages
- [ ] Worker count auto-scaling appropriately
- [ ] S3 bucket size growing as expected
- [ ] OpenSearch cluster healthy (green status)

## Senior-Level Features

✅ **Dead Letter Queue Strategy**: Analyzes 403, 429, 5xx errors differently  
✅ **Cost Optimization**: Spot instances, S3 lifecycle policies  
✅ **Observability**: CloudWatch dashboards, custom metrics  
✅ **Politeness Engine**: Per-domain rate limiting with Redis  
✅ **Deduplication**: Bloom filter approximation (24h window)  
✅ **Auto-Scaling**: Queue depth → worker count (0-50 tasks)  
✅ **VPC Security**: Workers in private subnets, NAT gateway  
✅ **Infrastructure as Code**: Complete AWS CDK stack  

## License

MIT
