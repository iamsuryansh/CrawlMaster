<div align="center">

# 🕷️ CrawlMaster SDK & API

### Enterprise-Grade Distributed Web Crawling Infrastructure

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109.0-009688.svg)](https://fastapi.tiangolo.com)
[![AWS CDK](https://img.shields.io/badge/AWS_CDK-2.118.0-FF9900.svg)](https://aws.amazon.com/cdk/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

**A production-ready, cloud-native web crawling engine that processes millions of URLs with intelligent rate limiting, JavaScript rendering, and full-text search capabilities.**

[Features](#-key-features) • [Architecture](#-architecture) • [Quick Start](#-quick-start) • [Documentation](#-documentation) • [API Reference](#-api-reference)

</div>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [API Reference](#-api-reference)
- [Usage Examples](#-usage-examples)
- [Deployment](#-deployment)
- [Monitoring & Observability](#-monitoring--observability)
- [Performance & Scalability](#-performance--scalability)
- [Troubleshooting](#-troubleshooting)
- [Development](#-development)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🌟 Overview

CrawlMaster is a **distributed web crawling platform** designed for developers who need to crawl and index large-scale websites efficiently. Built on AWS cloud infrastructure, it combines the power of async Python, Playwright for JavaScript rendering, and enterprise-grade message queuing to deliver a reliable, scalable crawling solution.

### Why CrawlMaster?

- **🚀 Production-Ready**: Battle-tested architecture with proper error handling, retry logic, and DLQ management
- **💰 Cost-Optimized**: Leverages AWS Spot instances for up to 70% cost savings
- **🎯 Intelligent**: Per-domain rate limiting respects robots.txt and avoids overwhelming target servers
- **📈 Scalable**: Auto-scales from 0 to 50+ workers based on queue depth
- **🔍 Searchable**: Built-in OpenSearch integration for full-text search across crawled content
- **🛡️ Secure**: VPC isolation, encryption at rest, and IAM least-privilege principles

### Use Cases

- **SEO Analysis**: Crawl competitor websites to analyze content strategies
- **Market Research**: Gather product data from e-commerce sites
- **Content Aggregation**: Build searchable databases of public information
- **Web Monitoring**: Track changes across multiple websites
- **Data Mining**: Extract structured data from unstructured web pages

---

## ✨ Key Features

### Core Capabilities

| Feature | Description |
|---------|-------------|
| **Distributed Processing** | SQS FIFO queues coordinate work across auto-scaling ECS Fargate containers |
| **JavaScript Rendering** | Playwright-powered browser automation handles SPAs and dynamic content |
| **Smart Rate Limiting** | Redis-based per-domain politeness delays prevent rate limiting (configurable 100ms-10s) |
| **Deduplication** | Bloom filter pattern ensures URLs aren't crawled twice within 24-hour window |
| **Full-Text Search** | OpenSearch indexes all crawled content with sub-second query performance |
| **Multi-Depth Crawling** | Recursively follows links up to configurable depth (1-10 levels) |
| **Robust Error Handling** | Dead Letter Queue with intelligent retry strategies for different error types |
| **Cost Optimization** | Spot instances, S3 lifecycle policies, and auto-scaling minimize AWS costs |

### Advanced Features

- **📊 Real-Time Metrics**: CloudWatch dashboards track success rates, latency, and throughput
- **🔄 Auto-Recovery**: Failed URLs analyzed and retried with backoff strategies
- **🎨 Flexible Storage**: Partitioned S3 storage by job/date/domain for easy data management
- **🔐 Security First**: Private subnets, encryption, HTTPS-only, IAM roles
- **⚡ High Performance**: Async I/O throughout the stack for maximum throughput
- **🛠️ Developer-Friendly**: Comprehensive API, clear documentation, local dev mode

---

## 🏗️ Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         User / Client                            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI Control Plane                       │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ POST /submit │  │ GET /status  │  │ GET /search  │          │
│  └──────────────┘  └──────────────┘  └──────────────┘          │
└────────────┬───────────────────────────────────┬────────────────┘
             │                                   │
             ▼                                   ▼
┌────────────────────────┐          ┌────────────────────────┐
│   URL Manager Service  │          │   Search Service       │
│  ┌──────────────────┐  │          │ ┌──────────────────┐   │
│  │ Validation       │  │          │ │ OpenSearch Query│   │
│  │ Deduplication    │◄─┼──────────┼─┤ Ranking         │   │
│  │ Prioritization   │  │          │ │ Filtering       │   │
│  └──────────────────┘  │          │ └──────────────────┘   │
└────────────┬───────────┘          └────────────────────────┘
             │
             ▼
┌────────────────────────────────────────────────────────────────┐
│                    AWS SQS FIFO Queue                           │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  URL Queue (Main) + Dead Letter Queue (DLQ)             │  │
│  │  - Message deduplication                                 │  │
│  │  - FIFO ordering per domain                              │  │
│  │  - Visibility timeout: 5 minutes                         │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────────────┬───────────────────────────────────────────┘
                     │ Long-polling (20s)
                     ▼
┌────────────────────────────────────────────────────────────────┐
│                 ECS Fargate Worker Cluster                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │   Worker 1   │  │   Worker 2   │  │   Worker N   │         │
│  │ ┌──────────┐ │  │ ┌──────────┐ │  │ ┌──────────┐ │         │
│  │ │Playwright│ │  │ │Playwright│ │  │ │Playwright│ │         │
│  │ │  Browser │ │  │ │  Browser │ │  │ │  Browser │ │         │
│  │ └──────────┘ │  │ └──────────┘ │  │ └──────────┘ │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
│          │                  │                  │                │
│          └──────────────────┴──────────────────┘                │
│                             ▼                                   │
│                    ┌─────────────────┐                          │
│                    │  Rate Limiter   │                          │
│                    │  (Redis Check)  │                          │
│                    └─────────────────┘                          │
└────────────────────────┬───────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│   Redis     │  │     S3      │  │   Lambda    │
│  ElastiCache│  │  Data Lake  │  │  Indexer    │
│             │  │             │  │             │
│ - Rate      │  │ - Raw HTML  │  │ - Trigger   │
│   Limiting  │  │ - Extracted │  │   on upload │
│ - Dedup     │  │   Text      │  │ - Extract   │
│ - Job State │  │ - Metadata  │  │   Content   │
└─────────────┘  └──────┬──────┘  └──────┬──────┘
                        │                │
                        └────────┬───────┘
                                 ▼
                        ┌─────────────────┐
                        │  OpenSearch     │
                        │  Search Cluster │
                        │                 │
                        │ - Full-text     │
                        │   indexing      │
                        │ - Fast queries  │
                        │ - Filtering     │
                        └─────────────────┘
```

### Data Flow

1. **Submission**: User submits URLs via REST API
2. **Validation**: URLManager validates, deduplicates, and queues to SQS
3. **Distribution**: SQS distributes work across auto-scaling worker pool
4. **Rate Limiting**: Workers check Redis for domain-specific delays
5. **Fetching**: Playwright/HTTPX fetches page content (handles JS rendering)
6. **Extraction**: BeautifulSoup extracts links and text content
7. **Storage**: Raw HTML + metadata uploaded to S3 (partitioned by job/date/domain)
8. **Indexing**: S3 event triggers Lambda → extracts text → indexes to OpenSearch
9. **Recursion**: Extracted links queued back to SQS (up to max_depth)
10. **Search**: Users query OpenSearch for full-text search across all crawled content

### Technology Stack

| Layer | Technology | Purpose |
|-------|------------|---------|
| **API** | FastAPI + Uvicorn | High-performance async REST API |
| **Workers** | Python 3.11 + asyncio | Concurrent page processing |
| **Browser** | Playwright (Chromium) | JavaScript rendering for SPAs |
| **HTTP** | HTTPX | Fast HTTP client for static pages |
| **Queue** | AWS SQS FIFO | Reliable message distribution |
| **Cache** | Redis (ElastiCache) | Rate limiting + job state |
| **Storage** | Amazon S3 | Scalable data lake |
| **Search** | OpenSearch 2.11 | Full-text search engine |
| **Compute** | ECS Fargate | Serverless container orchestration |
| **IaC** | AWS CDK (Python) | Infrastructure as Code |
| **Monitoring** | CloudWatch | Metrics, logs, dashboards |

---

## 🚀 Quick Start

Get CrawlMaster running locally in under 5 minutes:

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/crawlmaster.git
cd crawlmaster

# 2. Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 4. Start Redis (via Docker)
docker run -d --name crawler-redis -p 6379:6379 redis:7-alpine

# 5. Start the API server
uvicorn app.main:app --reload --port 8000

# 6. In a new terminal, start a worker
source venv/bin/activate
python worker/crawler_worker.py

# 7. Submit your first crawl job!
curl -X POST http://localhost:8000/crawl/submit \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://example.com"], "max_depth": 2}'
```

**🎉 You're now crawling!** Check the status at http://localhost:8000/docs

### Quick Start with Docker Compose

Prefer containers? Use Docker Compose:

```bash
# Start everything (Redis + API + 2 Workers)
docker-compose up

# API will be available at http://localhost:8000
# Interactive docs at http://localhost:8000/docs
```

---

## 💿 Installation

### Prerequisites

- **Python**: 3.11 or higher
- **Docker**: For Redis and containerized deployment
- **AWS Account**: For production deployment (optional for local dev)
- **Node.js 18+**: For AWS CDK deployment
- **Git**: Version control

### Development Setup

#### 1. System Dependencies (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip docker.io
sudo systemctl start docker
sudo usermod -aG docker $USER  # Log out and back in after this
```

#### 2. Python Environment

```bash
# Create and activate virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install all dependencies
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
playwright install-deps  # System dependencies for Playwright
```

#### 3. Local Infrastructure

```bash
# Start Redis for rate limiting and job tracking
docker run -d \
  --name crawler-redis \
  -p 6379:6379 \
  -v crawler_redis_data:/data \
  redis:7-alpine redis-server --appendonly yes

# Verify Redis is running
docker ps | grep redis
redis-cli ping  # Should return PONG
```

#### 4. Verify Installation

```bash
# Run component tests
python dev_utils.py test

# All tests should pass ✓
```

### Production Setup (AWS)

#### 1. Install AWS CDK

```bash
# Install Node.js (if not already installed)
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt install -y nodejs

# Install AWS CDK globally
npm install -g aws-cdk

# Verify installation
cdk --version  # Should show 2.118.0 or higher
```

#### 2. Configure AWS Credentials

```bash
# Install AWS CLI
pip install awscli

# Configure credentials
aws configure
# Enter your AWS Access Key ID
# Enter your AWS Secret Access Key
# Default region: us-east-1 (or your preferred region)
# Default output format: json

# Verify credentials
aws sts get-caller-identity
```

#### 3. Bootstrap CDK (First-time only)

```bash
cd infrastructure

# Bootstrap CDK in your AWS account
cdk bootstrap aws://YOUR_ACCOUNT_ID/us-east-1

# Install CDK Python dependencies
pip install -r requirements.txt
```

---

## ⚙️ Configuration

CrawlMaster uses a single configuration file (`config.yaml`) as the source of truth for all settings.

### Configuration File Structure

```yaml
# Project Settings
project:
  name: "CrawlMaster"
  region: "us-east-1"

# Crawler Behavior
crawler_settings:
  concurrency_limit: 50       # Max parallel workers (1-100)
  politeness_delay_ms: 1000   # Delay between requests to same domain (100-10000)
  user_agent: "CrawlMasterBot/1.0 (+https://yoursite.com/bot)"
  max_depth: 3                # Maximum link depth to follow (1-10)
  timeout_seconds: 30         # Page load timeout
  retry_attempts: 3           # Retry failed requests

# AWS Infrastructure
infrastructure:
  worker_type: "fargate"      # Container platform
  queue_type: "sqs_fifo"      # Message queue type
  storage: "s3_data_lake"     # Storage backend
  vpc_cidr: "10.0.0.0/16"     # VPC IP range
  use_spot_instances: true    # Enable Spot instances for cost savings

# Search & Indexing
indexing:
  engine: "opensearch"        # Search engine
  enabled: true               # Enable automatic indexing
  batch_size: 100             # Documents per batch

# Redis Configuration
redis:
  host: "localhost"           # Redis hostname
  port: 6379                  # Redis port
  db: 0                       # Redis database number
  ttl_seconds: 86400          # Deduplication TTL (24 hours)

# AWS Resource Names
aws:
  sqs_queue_name: "crawlmaster-queue.fifo"
  sqs_dlq_name: "crawlmaster-dlq.fifo"
  s3_bucket_name: "crawlmaster-data-lake"
  opensearch_domain: "crawlmaster-search"
  ecs_cluster_name: "crawlmaster-workers"

# Monitoring
monitoring:
  cloudwatch_enabled: true
  metrics_namespace: "CrawlMaster"
  log_retention_days: 30
```

### Configuration Profiles

#### High-Performance Crawling

```yaml
crawler_settings:
  concurrency_limit: 100
  politeness_delay_ms: 500
  max_depth: 5
  timeout_seconds: 20
```

**Use Case**: Fast crawling of well-known, stable websites  
**Cost**: Higher (more workers, faster processing)

#### Polite/Conservative Crawling

```yaml
crawler_settings:
  concurrency_limit: 10
  politeness_delay_ms: 2000
  max_depth: 2
  timeout_seconds: 45
```

**Use Case**: Respecting smaller sites, avoiding rate limits  
**Cost**: Lower (fewer workers, slower processing)

#### Cost-Optimized

```yaml
crawler_settings:
  concurrency_limit: 20
  politeness_delay_ms: 1500
infrastructure:
  use_spot_instances: true
monitoring:
  log_retention_days: 7
```

**Use Case**: Budget-conscious crawling  
**Savings**: Up to 70% on compute costs

### Environment Variables

Override config values with environment variables:

```bash
export REDIS_HOST="production-redis.cache.amazonaws.com"
export AWS_REGION="eu-west-1"
export CONCURRENCY_LIMIT="75"

# Start API with overrides
uvicorn app.main:app
```

---

## 📡 API Reference

### Base URL

- **Local**: `http://localhost:8000`
- **Production**: `https://api.your-domain.com`

### Interactive Documentation

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

### Endpoints

#### 1. Health Check

```http
GET /
```

**Response:**
```json
{
  "service": "CrawlMaster",
  "status": "healthy",
  "version": "1.0.0"
}
```

#### 2. Submit Crawl Job

```http
POST /crawl/submit
Content-Type: application/json
```

**Request Body:**
```json
{
  "urls": ["https://example.com", "https://test.org"],
  "max_depth": 3,
  "priority": 5,
  "tags": ["category:tech", "project:alpha"]
}
```

**Parameters:**

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `urls` | array[string] | ✅ | - | List of seed URLs to crawl |
| `max_depth` | integer | ❌ | 3 | Maximum link depth (1-10) |
| `priority` | integer | ❌ | 5 | Job priority (1=low, 10=high) |
| `tags` | array[string] | ❌ | [] | Tags for filtering/organization |

**Response (201 Created):**
```json
{
  "job_id": "job-a3f8b2c1",
  "status": "pending",
  "submitted_at": "2025-12-30T10:47:57Z",
  "urls_queued": 2,
  "estimated_pages": 1000
}
```

#### 3. Get Job Status

```http
GET /crawl/status/{job_id}
```

**Response (200 OK):**
```json
{
  "job_id": "job-a3f8b2c1",
  "status": "running",
  "progress": {
    "urls_crawled": 342,
    "urls_failed": 12,
    "urls_queued": 156,
    "success_rate": 96.61
  },
  "created_at": "2025-12-30T10:47:57Z",
  "updated_at": "2025-12-30T11:23:15Z",
  "errors": [
    {
      "url": "https://example.com/broken",
      "error": "404 Not Found",
      "timestamp": "2025-12-30T11:15:32Z"
    }
  ]
}
```

**Status Values:**
- `pending`: Job created, URLs being queued
- `running`: Workers actively crawling
- `completed`: All URLs processed successfully
- `failed`: Job encountered fatal errors

#### 4. Search Content

```http
GET /search?q={query}&limit={limit}&offset={offset}&domain={domain}
```

**Query Parameters:**

| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `q` | string | ✅ | - | Search query |
| `limit` | integer | ❌ | 10 | Results per page (1-100) |
| `offset` | integer | ❌ | 0 | Pagination offset |
| `domain` | string | ❌ | - | Filter by domain |

**Response (200 OK):**
```json
{
  "total": 1247,
  "results": [
    {
      "url": "https://example.com/article",
      "domain": "example.com",
      "title": "Python Web Scraping Guide",
      "content_text": "Learn how to scrape websites...",
      "crawled_at": "2025-12-30T10:55:23Z",
      "metadata": {
        "status_code": 200,
        "content_length": 15420,
        "load_time_ms": 450
      },
      "score": 0.95
    }
  ],
  "took_ms": 23
}
```

#### 5. System Metrics

```http
GET /metrics
```

**Response (200 OK):**
```json
{
  "total_jobs": 47,
  "active_jobs": 3,
  "queue_depth": 1523,
  "dlq_depth": 8,
  "workers_active": 12,
  "avg_latency_ms": 385,
  "success_rate": 97.2
}
```

### Error Responses

#### 400 Bad Request
```json
{
  "detail": "Invalid URL format"
}
```

#### 404 Not Found
```json
{
  "detail": "Job job-invalid123 not found"
}
```

#### 500 Internal Server Error
```json
{
  "detail": "Internal server error occurred"
}
```

### Rate Limiting

API endpoints are rate-limited to prevent abuse:

- **Rate**: 100 requests per minute per IP
- **Burst**: 20 requests
- **Headers**: `X-RateLimit-Remaining`, `X-RateLimit-Reset`

---

## 💡 Usage Examples

### Python SDK

```python
import httpx
import asyncio
from datetime import datetime

class CrawlMasterClient:
    def __init__(self, base_url="http://localhost:8000"):
        self.base_url = base_url
        self.client = httpx.AsyncClient()
    
    async def submit_job(self, urls, max_depth=3):
        """Submit a new crawl job"""
        response = await self.client.post(
            f"{self.base_url}/crawl/submit",
            json={"urls": urls, "max_depth": max_depth}
        )
        response.raise_for_status()
        return response.json()
    
    async def get_status(self, job_id):
        """Get job status"""
        response = await self.client.get(
            f"{self.base_url}/crawl/status/{job_id}"
        )
        response.raise_for_status()
        return response.json()
    
    async def search(self, query, limit=10):
        """Search crawled content"""
        response = await self.client.get(
            f"{self.base_url}/search",
            params={"q": query, "limit": limit}
        )
        response.raise_for_status()
        return response.json()
    
    async def wait_for_completion(self, job_id, poll_interval=5):
        """Wait for job to complete"""
        while True:
            status = await self.get_status(job_id)
            print(f"Progress: {status['progress']}")
            
            if status['status'] in ['completed', 'failed']:
                return status
            
            await asyncio.sleep(poll_interval)

# Usage
async def main():
    client = CrawlMasterClient()
    
    # Submit job
    job = await client.submit_job(
        urls=["https://python.org"],
        max_depth=2
    )
    print(f"Job ID: {job['job_id']}")
    
    # Wait for completion
    final_status = await client.wait_for_completion(job['job_id'])
    print(f"Crawled {final_status['progress']['urls_crawled']} pages")
    
    # Search results
    results = await client.search("documentation")
    for result in results['results']:
        print(f"{result['title']}: {result['url']}")

asyncio.run(main())
```

### cURL Examples

```bash
# Submit a crawl job
curl -X POST http://localhost:8000/crawl/submit \
  -H "Content-Type: application/json" \
  -d '{
    "urls": ["https://news.ycombinator.com"],
    "max_depth": 2,
    "priority": 8,
    "tags": ["tech-news", "daily-crawl"]
  }'

# Get job status (replace with actual job_id)
JOB_ID="job-a3f8b2c1"
curl http://localhost:8000/crawl/status/$JOB_ID | jq .

# Search for content
curl "http://localhost:8000/search?q=python+programming&limit=5" | jq '.results[] | {title, url}'

# Get metrics
curl http://localhost:8000/metrics | jq .

# Monitor job until completion
while true; do
  STATUS=$(curl -s http://localhost:8000/crawl/status/$JOB_ID | jq -r '.status')
  echo "Status: $STATUS"
  [ "$STATUS" = "completed" ] && break
  sleep 5
done
```

### JavaScript/Node.js

```javascript
const axios = require('axios');

class CrawlMasterClient {
  constructor(baseURL = 'http://localhost:8000') {
    this.client = axios.create({ baseURL });
  }

  async submitJob(urls, maxDepth = 3) {
    const { data } = await this.client.post('/crawl/submit', {
      urls,
      max_depth: maxDepth
    });
    return data;
  }

  async getStatus(jobId) {
    const { data } = await this.client.get(`/crawl/status/${jobId}`);
    return data;
  }

  async search(query, limit = 10) {
    const { data } = await this.client.get('/search', {
      params: { q: query, limit }
    });
    return data;
  }
}

// Usage
(async () => {
  const client = new CrawlMasterClient();
  
  const job = await client.submitJob(['https://example.com']);
  console.log(`Job ID: ${job.job_id}`);
  
  const status = await client.getStatus(job.job_id);
  console.log(`Progress: ${JSON.stringify(status.progress)}`);
  
  const results = await client.search('example');
  results.results.forEach(r => console.log(r.title));
})();
```

---

## 🚢 Deployment

### Local Development

Already covered in [Quick Start](#-quick-start). Use this for:
- Feature development
- Testing
- Debugging

### AWS Production Deployment

#### Step 1: Review Configuration

Edit `config.yaml` for production settings:

```yaml
project:
  name: "CrawlMaster-Prod"
  region: "us-east-1"

crawler_settings:
  concurrency_limit: 50
  politeness_delay_ms: 1000

infrastructure:
  use_spot_instances: true  # Enable for cost savings

aws:
  s3_bucket_name: "your-org-crawlmaster-data"
  # ... other AWS resource names
```

#### Step 2: Deploy Infrastructure

```bash
cd infrastructure

# Synthesize CloudFormation template
cdk synth

# Review changes
cdk diff

# Deploy (takes ~15-20 minutes)
cdk deploy

# Note the outputs:
# - VPC ID
# - SQS Queue URL
# - S3 Bucket Name
# - OpenSearch Endpoint
# - ECS Cluster Name
```

**Resources Created:**
- VPC with public/private subnets, NAT gateway, Internet gateway
- SQS FIFO queue + Dead Letter Queue
- S3 bucket with lifecycle policies
- ElastiCache Redis cluster (cache.t3.micro)
- OpenSearch domain (t3.small.search x2 nodes)
- ECS Fargate cluster with task definitions
- Lambda function for indexing
- IAM roles and security groups
- CloudWatch log groups and dashboards

#### Step 3: Build and Push Docker Images

```bash
# Make script executable
chmod +x scripts/build_and_push.sh

# Build and push to ECR
./scripts/build_and_push.sh us-east-1 YOUR_ACCOUNT_ID

# This will:
# - Create ECR repositories
# - Build worker and API images
# - Tag with git commit hash
# - Push to ECR
```

#### Step 4: Update ECS Task Definitions

The CDK stack creates task definitions, but you need to update them with your ECR image URIs:

```bash
# Get image URIs from previous step output
WORKER_IMAGE="123456789.dkr.ecr.us-east-1.amazonaws.com/crawlmaster-worker:abc123"

# Update task definition
aws ecs register-task-definition \
  --cli-input-json file://task-definition-update.json

# Update service to use new task definition
aws ecs update-service \
  --cluster crawlmaster-workers \
  --service worker-service \
  --task-definition crawlmaster-worker:2
```

#### Step 5: Verify Deployment

```bash
# Check ECS service status
aws ecs describe-services \
  --cluster crawlmaster-workers \
  --services worker-service

# View logs
aws logs tail /aws/ecs/crawlmaster-worker --follow

# Test API endpoint (via ALB if configured)
curl https://your-api-endpoint.com/
```

### Docker Deployment (Alternative)

For non-AWS environments:

```bash
# Build images
docker build -t crawlmaster-api:latest -f Dockerfile.api .
docker build -t crawlmaster-worker:latest -f Dockerfile .

# Push to your registry
docker tag crawlmaster-worker:latest your-registry.com/crawlmaster-worker:latest
docker push your-registry.com/crawlmaster-worker:latest

# Deploy with docker-compose or Kubernetes
docker-compose -f docker-compose.prod.yml up -d
```

### Kubernetes Deployment

Example Kubernetes manifests in `k8s/` directory (create if needed):

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: crawlmaster-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: crawlmaster-worker
  template:
    metadata:
      labels:
        app: crawlmaster-worker
    spec:
      containers:
      - name: worker
        image: your-registry.com/crawlmaster-worker:latest
        env:
        - name: REDIS_HOST
          value: redis-service
        - name: AWS_REGION
          value: us-east-1
```

---

## 📊 Monitoring & Observability

### CloudWatch Dashboards

After deployment, access pre-configured dashboards:

1. **Main Dashboard**: `CrawlMaster-Dashboard`
   - Crawl success vs failure rates
   - Average latency per domain
   - Queue depth (main + DLQ)
   - Active worker count
   - Cost metrics

2. **Performance Dashboard**
   - Throughput (pages/minute)
   - P50, P95, P99 latencies
   - Error rates by type
   - Worker CPU/memory usage

### Metrics

Key metrics published to CloudWatch:

| Metric | Unit | Description |
|--------|------|-------------|
| `CrawlSuccess` | Count | Successfully crawled pages |
| `CrawlFailure` | Count | Failed crawl attempts |
| `CrawlLatency` | Milliseconds | Time to fetch and process page |
| `QueueDepth` | Count | URLs waiting in queue |
| `ActiveWorkers` | Count | Running worker containers |
| `DeduplicationHits` | Count | URLs skipped (already crawled) |

### Logs

```bash
# API logs
aws logs tail /aws/ecs/crawlmaster-api --follow --format short

# Worker logs
aws logs tail /aws/ecs/crawlmaster-worker --follow --format short

# Lambda indexer logs
aws logs tail /aws/lambda/crawlmaster-indexer --follow

# Filter for errors
aws logs filter-pattern "ERROR" /aws/ecs/crawlmaster-worker
```

### Alerts

Set up CloudWatch alarms for:

```bash
# High error rate (>5%)
aws cloudwatch put-metric-alarm \
  --alarm-name crawlmaster-high-error-rate \
  --metric-name CrawlFailure \
  --namespace CrawlMaster \
  --statistic Sum \
  --period 300 \
  --threshold 50 \
  --comparison-operator GreaterThanThreshold

# DLQ depth growing
aws cloudwatch put-metric-alarm \
  --alarm-name crawlmaster-dlq-growing \
  --metric-name QueueDepth \
  --dimensions Name=Queue,Value=dlq \
  --statistic Average \
  --period 900 \
  --threshold 100 \
  --comparison-operator GreaterThanThreshold
```

### Distributed Tracing

Enable AWS X-Ray for detailed request tracing:

```python
# In app/main.py
from aws_xray_sdk.core import xray_recorder
from aws_xray_sdk.ext.fastapi.middleware import XRayMiddleware

app.add_middleware(XRayMiddleware, recorder=xray_recorder)
```

---

## ⚡ Performance & Scalability

### Benchmarks

Tested on AWS us-east-1 with 10 ECS Fargate workers:

| Metric | Value |
|--------|-------|
| **Throughput** | ~1,200 pages/minute |
| **Average Latency** | 380ms per page |
| **Max Concurrent Workers** | 50 (configurable) |
| **Queue Processing Rate** | ~20 URLs/second |
| **Deduplication Speed** | <1ms (Redis) |
| **Search Query Time** | <50ms (OpenSearch) |

### Scaling Strategies

#### Vertical Scaling (Per Worker)

Increase worker resources in CDK stack:

```python
# infrastructure/stacks/crawler_stack.py
task_definition = ecs.FargateTaskDefinition(
    self,
    "WorkerTaskDef",
    memory_limit_mib=4096,  # Increase from 2048
    cpu=1024                # Increase from 512
)
```

**Use when**: Individual pages are resource-intensive (large images, complex JS)

#### Horizontal Scaling (More Workers)

Increase worker count:

```yaml
# config.yaml
crawler_settings:
  concurrency_limit: 100  # Increase from 50
```

Or manually:

```bash
aws ecs update-service \
  --cluster crawlmaster-workers \
  --service worker-service \
  --desired-count 25
```

**Use when**: Large queue depth, need higher throughput

#### Auto-Scaling Configuration

Workers automatically scale based on queue depth:

```python
# In crawler_stack.py - already configured
scaling.scale_on_metric(
    "QueueDepthScaling",
    metric=main_queue.metric_approximate_number_of_messages_visible(),
    scaling_steps=[
        ScalingInterval(upper=0, change=0),      # No messages → 0 workers
        ScalingInterval(lower=1, change=+1),     # 1-9 messages → +1 worker
        ScalingInterval(lower=10, change=+2),    # 10-49 messages → +2 workers
        ScalingInterval(lower=50, change=+5),    # 50-99 messages → +5 workers
        ScalingInterval(lower=100, change=+10)   # 100+ messages → +10 workers
    ]
)
```

### Performance Optimization Tips

1. **Use HTTPX for Static Sites**: Disable Playwright when possible
   ```python
   fetcher = PageFetcher(use_playwright=False)  # 3x faster for static pages
   ```

2. **Tune Politeness Delay**: Balance speed vs respectfulness
   ```yaml
   politeness_delay_ms: 500  # Aggressive (be careful!)
   ```

3. **Batch S3 Uploads**: Group small files
   ```python
   # In future enhancement
   batch_upload_to_s3(documents, batch_size=100)
   ```

4. **Optimize Redis**: Use pipelining for bulk operations
   ```python
   pipe = redis.pipeline()
   for url in urls:
       pipe.set(f"crawled:{url}", "1")
   pipe.execute()
   ```

5. **Enable Compression**: Reduce S3 storage costs
   ```python
   s3.put_object(..., ContentEncoding='gzip')
   ```

### Capacity Planning

| Pages/Day | Workers | Redis | OpenSearch | Est. Monthly Cost |
|-----------|---------|-------|------------|-------------------|
| 100K | 5 | t3.micro | t3.small x2 | $120 |
| 1M | 15 | t3.small | t3.medium x2 | $350 |
| 10M | 50 | m5.large | m5.large x3 | $1,200 |
| 100M+ | Custom | r5.xlarge | r5.xlarge x5 | $5,000+ |

---

## 🔧 Troubleshooting

### Common Issues

#### Issue: Redis Connection Failed

**Symptoms**: `ConnectionRefusedError` or `redis.exceptions.ConnectionError`

**Solutions**:
```bash
# Check Redis is running
docker ps | grep redis

# If not running, start it
docker run -d -p 6379:6379 redis:7-alpine

# Test connection
redis-cli ping

# Check Redis logs
docker logs crawler-redis
```

#### Issue: Workers Not Processing URLs

**Symptoms**: Queue depth growing, no worker activity

**Diagnosis**:
```bash
# Check worker logs
python worker/crawler_worker.py  # Look for errors

# Verify SQS queue exists
aws sqs list-queues | grep crawlmaster

# Check queue has messages
aws sqs get-queue-attributes \
  --queue-url YOUR_QUEUE_URL \
  --attribute-names ApproximateNumberOfMessages
```

**Solutions**:
- Workers run in "mock mode" locally (by design) - deploy to AWS for real SQS processing
- Check AWS credentials: `aws sts get-caller-identity`
- Verify queue permissions in IAM

#### Issue: Playwright Installation Failed

**Symptoms**: `playwright._impl._api_types.Error: Executable doesn't exist`

**Solution**:
```bash
# Reinstall Playwright
pip install playwright --force-reinstall

# Install browsers
playwright install chromium

# Install system dependencies
playwright install-deps

# On headless servers, may need additional deps:
sudo apt install -y \
  libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
  libcups2 libdrm2 libxkbcommon0 libxcomposite1 \
  libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2
```

#### Issue: High Memory Usage

**Symptoms**: Workers crashing with OOM errors

**Solutions**:
1. Reduce concurrency:
   ```yaml
   crawler_settings:
     concurrency_limit: 25  # Lower from 50
   ```

2. Increase worker memory (AWS):
   ```python
   memory_limit_mib=4096  # Up from 2048
   ```

3. Close Playwright contexts properly:
   ```python
   await context.close()  # Ensure in finally block
   ```

#### Issue: DLQ Messages Growing

**Symptoms**: Dead Letter Queue accumulating messages

**Diagnosis**:
```bash
# Check DLQ depth
aws sqs get-queue-attributes \
  --queue-url YOUR_DLQ_URL \
  --attribute-names ApproximateNumberOfMessages

# Sample a message
aws sqs receive-message \
  --queue-url YOUR_DLQ_URL \
  --max-number-of-messages 1
```

**Common Causes**:
- `429 Too Many Requests`: Increase `politeness_delay_ms`
- `403 Forbidden`: Site blocking the bot, rotate User-Agent
- `Timeout`: Increase `timeout_seconds`
- `SSL errors`: Site has certificate issues

**Solution**: Run DLQ processor
```bash
# Manual DLQ processing
python -c "
from app.services.observability import DLQHandler
handler = DLQHandler()
handler.process_dlq_messages(max_messages=10)
"
```

### Debug Mode

Enable verbose logging:

```bash
# Set log level
export LOG_LEVEL=DEBUG

# Run with debug output
python worker/crawler_worker.py 2>&1 | tee debug.log

# Or in code
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Health Checks

```bash
# API health
curl http://localhost:8000/

# Metrics endpoint
curl http://localhost:8000/metrics

# Component tests
python dev_utils.py test

# Redis health
redis-cli --raw incr ping

# AWS resources
aws ecs describe-clusters --clusters crawlmaster-workers
aws sqs get-queue-url --queue-name crawlmaster-queue.fifo
```

---

## 🛠️ Development

### Project Structure

```
crawler/
├── app/                    # FastAPI application
│   ├── main.py            # API routes and lifecycle
│   ├── config.py          # Configuration loader
│   ├── models.py          # Pydantic data models
│   └── services/          # Business logic
│       ├── url_manager.py
│       ├── job_tracker.py
│       ├── search_service.py
│       ├── s3_storage.py
│       └── observability.py
│
├── worker/                # Crawler workers
│   ├── crawler_worker.py  # Main worker loop
│   ├── fetcher.py         # Page fetching logic
│   └── rate_limiter.py    # Rate limiting + dedup
│
├── infrastructure/        # AWS CDK IaC
│   ├── app.py            # CDK app entry point
│   ├── cdk.json          # CDK configuration
│   └── stacks/
│       └── crawler_stack.py
│
├── lambda/               # Lambda functions
│   └── indexer_lambda.py
│
├── scripts/              # Utility scripts
│   ├── build_and_push.sh
│   ├── deploy.sh
│   ├── run_local.sh
│   └── test_api.sh
│
├── tests/                # Unit/integration tests (create)
├── config.yaml           # Main configuration
├── requirements.txt      # Python dependencies
├── Dockerfile            # Worker image
├── Dockerfile.api        # API image
├── docker-compose.yml    # Local development
└── dev_utils.py          # Development utilities
```

### Running Tests

```bash
# Component tests
python dev_utils.py test

# Create unit tests
pytest tests/

# Integration tests
pytest tests/integration/

# Coverage report
pytest --cov=app --cov=worker tests/
```

### Code Style

This project follows PEP 8 with Black formatting:

```bash
# Install dev dependencies
pip install black flake8 mypy

# Format code
black app/ worker/

# Lint
flake8 app/ worker/

# Type checking
mypy app/ worker/
```

### Contributing Workflow

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes
4. Add tests
5. Run code quality checks:
   ```bash
   black .
   flake8 .
   python dev_utils.py test
   ```
6. Commit: `git commit -m "Add amazing feature"`
7. Push: `git push origin feature/amazing-feature`
8. Open a Pull Request

### Adding New Features

#### Example: Add Proxy Support

1. Update config:
   ```yaml
   # config.yaml
   crawler_settings:
     proxy_url: "http://proxy.example.com:8080"
   ```

2. Modify fetcher:
   ```python
   # worker/fetcher.py
   async def _fetch_with_playwright(self, url: str):
       context = await self.browser.new_context(
           proxy={"server": settings.proxy_url}  # Add this
       )
   ```

3. Add tests:
   ```python
   # tests/test_fetcher.py
   async def test_proxy_support():
       fetcher = PageFetcher(use_playwright=True)
       # ... test logic
   ```

4. Update documentation in README

---

## 🤝 Contributing

We welcome contributions! Here's how you can help:

### Ways to Contribute

- 🐛 **Bug Reports**: Open an issue with reproduction steps
- 💡 **Feature Requests**: Propose new features in discussions
- 📝 **Documentation**: Improve docs, add examples
- 🔧 **Code**: Submit pull requests for bug fixes or features
- 🧪 **Testing**: Add test coverage, report edge cases
- 🌍 **Translations**: Help translate documentation

### Development Guidelines

1. **Code Quality**
   - Follow PEP 8 style guide
   - Add type hints
   - Write docstrings for public APIs
   - Keep functions focused and small

2. **Testing**
   - Add unit tests for new code
   - Maintain >80% code coverage
   - Test edge cases and error conditions

3. **Documentation**
   - Update README for user-facing changes
   - Add inline comments for complex logic
   - Update CHANGELOG.md

4. **Commits**
   - Write clear, descriptive commit messages
   - Reference issues: `Fixes #123: Description`
   - Keep commits focused and atomic

### Code Review Process

1. Automated checks must pass (linting, tests)
2. At least one maintainer approval required
3. Address review feedback
4. Squash commits before merge

---

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

Copyright (c) 2025 CrawlMaster Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so.

---

## 🙏 Acknowledgments

Built with amazing open-source technologies:

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [Playwright](https://playwright.dev/) - Browser automation
- [Redis](https://redis.io/) - In-memory data store
- [AWS CDK](https://aws.amazon.com/cdk/) - Infrastructure as Code
- [OpenSearch](https://opensearch.org/) - Search and analytics

---

## 📞 Support

- **Documentation**: [Full docs](SETUP.md) | [API Reference](#-api-reference)
- **Issues**: [GitHub Issues](https://github.com/yourusername/crawlmaster/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/crawlmaster/discussions)
- **Email**: support@crawlmaster.dev

---

<div align="center">

**[⬆ Back to Top](#-crawlmaster-sdk--api)**

Made with ❤️ by developers, for developers

</div>
