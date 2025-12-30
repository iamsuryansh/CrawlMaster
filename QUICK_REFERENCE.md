# 🚀 CrawlMaster Quick Reference Card

## One-Line Summary
**Distributed web crawler**: FastAPI + SQS + ECS Fargate + Playwright + Redis + OpenSearch on AWS

---

## 📋 Essential Commands

### Local Development
```bash
# Quick start (all-in-one)
./scripts/run_local.sh

# OR manually:
docker run -d -p 6379:6379 redis:7-alpine
uvicorn app.main:app --reload --port 8000
python worker/crawler_worker.py
```

### AWS Deployment
```bash
cd infrastructure && cdk deploy                    # Deploy infra
./scripts/build_and_push.sh us-east-1 ACCOUNT_ID  # Push images
```

### Testing
```bash
python dev_utils.py test     # Test all components
./scripts/test_api.sh        # Test API endpoints
```

---

## 🌐 API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Health check |
| `/crawl/submit` | POST | Submit URLs to crawl |
| `/crawl/status/{job_id}` | GET | Get job progress |
| `/search?q=query` | GET | Search indexed content |
| `/metrics` | GET | System metrics |

**Example - Submit Job:**
```bash
curl -X POST http://localhost:8000/crawl/submit \
  -H "Content-Type: application/json" \
  -d '{"urls": ["https://example.com"], "max_depth": 2}'
```

---

## ⚙️ Key Configuration (`config.yaml`)

```yaml
crawler_settings:
  concurrency_limit: 50      # Max parallel workers
  politeness_delay_ms: 1000  # Per-domain delay
  max_depth: 3               # Link depth to follow
  
infrastructure:
  use_spot_instances: true   # 70% cost savings
```

---

## 📂 Critical Files

| File | Purpose |
|------|---------|
| `config.yaml` | **Main configuration** |
| `app/main.py` | FastAPI application |
| `worker/crawler_worker.py` | Worker main loop |
| `infrastructure/stacks/crawler_stack.py` | AWS infrastructure |
| `requirements.txt` | Python dependencies |

---

## 🏗️ Architecture (10-Second Version)

```
API → SQS Queue → Workers → S3 → Lambda → OpenSearch
         ↑           ↓
         └── Redis ──┘
       (rate limit)
```

---

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| Redis connection error | `docker run -d -p 6379:6379 redis:7-alpine` |
| Worker not starting | Check SQS queue exists or run in mock mode |
| Playwright error | `playwright install chromium` |
| AWS permissions | Verify IAM role has S3/SQS/OpenSearch access |

---

## 📊 Monitoring Checklist

- [ ] CloudWatch dashboard: success rate > 95%
- [ ] Queue depth trending down
- [ ] Workers auto-scaling properly
- [ ] DLQ has < 1% of messages
- [ ] S3 bucket growing as expected

---

## 🎯 Performance Tuning

**Fast Crawling:**
```yaml
concurrency_limit: 100
politeness_delay_ms: 500
```

**Polite Crawling:**
```yaml
concurrency_limit: 10
politeness_delay_ms: 2000
```

---

## 💡 Pro Tips

1. **Local Dev**: Use `docker-compose up` for instant environment
2. **Testing**: `python dev_utils.py test` validates all components
3. **Costs**: Enable spot instances for 70% savings
4. **Monitoring**: Check `/metrics` endpoint for real-time stats
5. **Debugging**: CloudWatch logs: `/aws/ecs/crawlmaster-worker`

---

## 📦 What Gets Crawled

1. **Seed URLs** → submitted via `/crawl/submit`
2. **Extract links** → from each page (up to `max_depth`)
3. **Respect domains** → can filter to same-domain only
4. **Store in S3** → partitioned by job/date/domain
5. **Index in OpenSearch** → full-text searchable

---

## 🔐 Security Notes

- ✅ Workers in private subnets
- ✅ Encryption at rest (S3, OpenSearch)
- ✅ IAM least privilege roles
- ✅ HTTPS enforced
- ✅ VPC security groups

---

## 📈 Scalability

- **Workers**: Auto-scale 0 → 50 (configurable)
- **Queue**: Handles millions of URLs
- **Storage**: S3 unlimited
- **Search**: OpenSearch horizontal scaling

---

## 💰 Cost Estimate

~$110-130/month for 1M pages with spot instances

---

## 🆘 Quick Help

- **Documentation**: `README.md`, `SETUP.md`, `PROJECT_STRUCTURE.md`
- **API Docs**: http://localhost:8000/docs (when running)
- **Component Tests**: `python dev_utils.py test`

---

## 🎓 Key Technologies

- **API**: FastAPI + Uvicorn
- **Workers**: Python asyncio + Playwright
- **Queue**: AWS SQS FIFO
- **Storage**: Amazon S3
- **Cache**: Redis (ElastiCache)
- **Search**: AWS OpenSearch
- **Containers**: Docker + ECS Fargate
- **IaC**: AWS CDK (Python)

---

**Status**: ✅ Production-Ready  
**License**: MIT  
**Created**: 2025-12-30
