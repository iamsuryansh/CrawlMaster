"""
Development and testing utilities for CrawlMaster.

Run this script to test components locally without AWS infrastructure.
"""

import asyncio
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def test_fetcher():
    """Test the page fetcher"""
    from worker.fetcher import PageFetcher
    
    logger.info("Testing PageFetcher...")
    
    fetcher = PageFetcher(use_playwright=False)  # Use HTTPX for faster testing
    await fetcher.initialize()
    
    # Test fetching
    test_url = "https://example.com"
    html, text, status_code, metadata = await fetcher.fetch(test_url)
    
    logger.info(f"Fetched {test_url}")
    logger.info(f"Status: {status_code}")
    logger.info(f"Title: {metadata.get('title')}")
    logger.info(f"Content length: {len(html) if html else 0} bytes")
    logger.info(f"Text length: {len(text) if text else 0} characters")
    
    # Test link extraction
    if html:
        links = await fetcher.extract_links(html, test_url)
        logger.info(f"Found {len(links)} links")
        for link in links[:5]:
            logger.info(f"  - {link}")
    
    await fetcher.cleanup()
    logger.info("✓ PageFetcher test complete")


async def test_rate_limiter():
    """Test the rate limiter"""
    from worker.rate_limiter import RateLimiter
    import time
    
    logger.info("Testing RateLimiter...")
    
    rate_limiter = RateLimiter()
    await rate_limiter.initialize()
    
    # Test same domain
    test_url = "https://example.com/page1"
    
    start = time.time()
    await rate_limiter.wait_if_needed(test_url)
    first_wait = time.time() - start
    
    start = time.time()
    await rate_limiter.wait_if_needed(test_url)
    second_wait = time.time() - start
    
    logger.info(f"First request: {first_wait:.3f}s wait")
    logger.info(f"Second request: {second_wait:.3f}s wait (should be ~1s)")
    
    await rate_limiter.cleanup()
    logger.info("✓ RateLimiter test complete")


async def test_deduplicator():
    """Test URL deduplication"""
    from worker.rate_limiter import URLDeduplicator
    
    logger.info("Testing URLDeduplicator...")
    
    dedup = URLDeduplicator()
    await dedup.initialize()
    
    job_id = "test-job"
    test_url = "https://example.com/test"
    
    # First check - should not be duplicate
    is_dup1 = await dedup.is_duplicate(test_url, job_id)
    logger.info(f"First check: is_duplicate={is_dup1} (should be False)")
    
    # Second check - should be duplicate
    is_dup2 = await dedup.is_duplicate(test_url, job_id)
    logger.info(f"Second check: is_duplicate={is_dup2} (should be True)")
    
    # Count
    count = await dedup.get_crawled_count(job_id)
    logger.info(f"Crawled count: {count}")
    
    await dedup.cleanup()
    logger.info("✓ URLDeduplicator test complete")


async def test_url_manager():
    """Test URL manager"""
    from app.services.url_manager import URLManager
    
    logger.info("Testing URLManager...")
    
    manager = URLManager()
    await manager.initialize()
    
    # Test URL validation
    valid_urls = [
        "https://example.com",
        "https://example.org/page",
        "https://test.com/path?query=value"
    ]
    
    invalid_urls = [
        "not-a-url",
        "ftp://example.com",
        "javascript:alert(1)"
    ]
    
    logger.info("Testing URL validation...")
    for url in valid_urls:
        assert manager._validate_url(url), f"Should be valid: {url}"
        logger.info(f"  ✓ {url}")
    
    for url in invalid_urls:
        assert not manager._validate_url(url), f"Should be invalid: {url}"
        logger.info(f"  ✗ {url}")
    
    # Test enqueuing
    job_id = "test-job"
    queued = await manager.enqueue_urls(valid_urls, job_id, 0, 3)
    logger.info(f"Queued {queued} URLs")
    
    await manager.cleanup()
    logger.info("✓ URLManager test complete")


async def test_job_tracker():
    """Test job tracker"""
    from app.services.job_tracker import JobTracker
    
    logger.info("Testing JobTracker...")
    
    tracker = JobTracker()
    await tracker.initialize()
    
    # Create job
    job_id = await tracker.create_job(
        urls=["https://example.com"],
        max_depth=2,
        priority=5,
        tags=["test"]
    )
    logger.info(f"Created job: {job_id}")
    
    # Get status
    status = await tracker.get_job_status(job_id)
    logger.info(f"Job status: {status.status}")
    logger.info(f"Progress: {status.progress}")
    
    # Update progress
    await tracker.update_job_progress(job_id, urls_crawled=5, urls_failed=1)
    
    # Get updated status
    status = await tracker.get_job_status(job_id)
    logger.info(f"Updated progress: {status.progress}")
    
    await tracker.cleanup()
    logger.info("✓ JobTracker test complete")


async def run_all_tests():
    """Run all tests"""
    logger.info("=" * 60)
    logger.info("CrawlMaster Component Tests")
    logger.info("=" * 60)
    logger.info("")
    
    tests = [
        ("PageFetcher", test_fetcher),
        ("RateLimiter", test_rate_limiter),
        ("URLDeduplicator", test_deduplicator),
        ("URLManager", test_url_manager),
        ("JobTracker", test_job_tracker),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            logger.info("")
            logger.info("-" * 60)
            await test_func()
            passed += 1
        except Exception as e:
            logger.error(f"✗ {name} test failed: {e}", exc_info=True)
            failed += 1
    
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"Tests complete: {passed} passed, {failed} failed")
    logger.info("=" * 60)


def generate_sample_crawl_data():
    """Generate sample data for testing search/indexing"""
    import json
    from pathlib import Path
    
    logger.info("Generating sample crawl data...")
    
    sample_data = []
    
    domains = ["example.com", "test.org", "sample.net"]
    topics = ["python", "javascript", "aws", "docker", "kubernetes"]
    
    for i in range(20):
        domain = domains[i % len(domains)]
        topic = topics[i % len(topics)]
        
        doc = {
            "url": f"https://{domain}/page-{i}",
            "domain": domain,
            "title": f"Page about {topic} - {i}",
            "content_text": f"This is a sample page about {topic}. " * 50,
            "crawled_at": datetime.utcnow().isoformat(),
            "metadata": {
                "status_code": 200,
                "content_length": 5000 + (i * 100),
                "load_time_ms": 300 + (i * 10)
            },
            "job_id": "sample-job"
        }
        
        sample_data.append(doc)
    
    # Save to file
    output_dir = Path("data/samples")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_file = output_dir / "sample_crawl_data.json"
    with open(output_file, 'w') as f:
        json.dump(sample_data, f, indent=2)
    
    logger.info(f"Generated {len(sample_data)} sample documents")
    logger.info(f"Saved to: {output_file}")


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "test":
            asyncio.run(run_all_tests())
        elif command == "generate":
            generate_sample_crawl_data()
        else:
            print(f"Unknown command: {command}")
            print("Usage: python dev_utils.py [test|generate]")
    else:
        # Run all tests by default
        asyncio.run(run_all_tests())
