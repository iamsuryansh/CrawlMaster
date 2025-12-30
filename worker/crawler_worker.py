import asyncio
import json
import logging
from typing import Optional
from datetime import datetime
from urllib.parse import urlparse

import boto3
import aioboto3
from botocore.exceptions import ClientError

from app.config import settings
from worker.fetcher import PageFetcher
from worker.rate_limiter import RateLimiter, URLDeduplicator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CrawlerWorker:
    """
    Distributed crawler worker that:
    1. Long-polls SQS for URLs
    2. Respects rate limits via Redis
    3. Fetches pages with Playwright/HTTPX
    4. Extracts links and queues them
    5. Uploads content to S3
    """
    
    def __init__(self):
        self.session = aioboto3.Session()
        self.queue_url = None
        self.dlq_url = None
        
        self.fetcher = PageFetcher(use_playwright=True)
        self.rate_limiter = RateLimiter()
        self.deduplicator = URLDeduplicator()
        
        self.running = False
        self.mock_mode = False
        
    async def initialize(self):
        """Initialize all components"""
        logger.info("Initializing CrawlerWorker...")
        
        # Initialize fetcher
        await self.fetcher.initialize()
        
        # Initialize rate limiter
        await self.rate_limiter.initialize()
        
        # Initialize deduplicator
        await self.deduplicator.initialize()
        
        # Get SQS queue URLs
        try:
            sqs = boto3.client('sqs', region_name=settings.aws_region)
            
            try:
                response = sqs.get_queue_url(QueueName=settings.sqs_queue_name)
                self.queue_url = response['QueueUrl']
                logger.info(f"Using SQS queue: {self.queue_url}")
            except ClientError as e:
                if e.response['Error']['Code'] == 'AWS.SimpleQueueService.NonExistentQueue':
                    logger.warning(f"Queue {settings.sqs_queue_name} not found. Running in MOCK mode.")
                    self.mock_mode = True
                else:
                    raise
                    
        except Exception as e:
            logger.warning(f"SQS initialization failed: {e}. Running in MOCK mode.")
            self.mock_mode = True
        
        logger.info("CrawlerWorker initialized successfully")
    
    async def cleanup(self):
        """Cleanup all resources"""
        logger.info("Cleaning up CrawlerWorker...")
        await self.fetcher.cleanup()
        await self.rate_limiter.cleanup()
        await self.deduplicator.cleanup()
    
    async def run(self):
        """Main worker loop"""
        self.running = True
        logger.info("CrawlerWorker starting main loop...")
        
        if self.mock_mode:
            logger.info("Running in MOCK mode - not polling SQS")
            logger.info("To run against real AWS, ensure SQS queues exist")
            # In mock mode, just wait
            while self.running:
                await asyncio.sleep(5)
            return
        
        while self.running:
            try:
                # Long-poll SQS
                message = await self._receive_message()
                
                if message:
                    await self._process_message(message)
                else:
                    # No messages, brief sleep
                    await asyncio.sleep(1)
                    
            except Exception as e:
                logger.error(f"Error in main loop: {e}", exc_info=True)
                await asyncio.sleep(5)
    
    async def _receive_message(self) -> Optional[dict]:
        """Receive a message from SQS"""
        try:
            async with self.session.client('sqs', region_name=settings.aws_region) as sqs:
                response = await sqs.receive_message(
                    QueueUrl=self.queue_url,
                    MaxNumberOfMessages=1,
                    WaitTimeSeconds=20,  # Long polling
                    AttributeNames=['All']
                )
                
                messages = response.get('Messages', [])
                
                if messages:
                    return messages[0]
                
                return None
                
        except Exception as e:
            logger.error(f"Error receiving message: {e}")
            return None
    
    async def _process_message(self, message: dict):
        """Process a single SQS message"""
        receipt_handle = message['ReceiptHandle']
        
        try:
            # Parse message body
            body = json.loads(message['Body'])
            
            url = body['url']
            job_id = body['job_id']
            depth = body['depth']
            max_depth = body['max_depth']
            parent_url = body.get('parent_url')
            
            logger.info(f"Processing URL: {url} (depth: {depth}/{max_depth}, job: {job_id})")
            
            # Check if already crawled
            if await self.deduplicator.is_duplicate(url, job_id):
                logger.info(f"Skipping duplicate URL: {url}")
                await self._delete_message(receipt_handle)
                return
            
            # Apply rate limiting
            wait_time = await self.rate_limiter.wait_if_needed(url)
            if wait_time > 0:
                logger.debug(f"Rate limited for {wait_time:.2f}s")
            
            # Fetch the page
            html, text, status_code, metadata = await self.fetcher.fetch(url)
            
            if html is None:
                logger.error(f"Failed to fetch {url} - status: {status_code}")
                # Move to DLQ or retry based on error type
                await self._handle_failure(url, job_id, status_code, metadata)
                await self._delete_message(receipt_handle)
                return
            
            # Mark as crawled
            await self.deduplicator.mark_as_crawled(url, job_id)
            
            # Upload to S3
            await self._upload_to_s3(url, html, text, metadata, job_id)
            
            # Extract and queue links if not at max depth
            if depth < max_depth:
                links = await self.fetcher.extract_links(html, url)
                
                # Filter links (optional: same domain only)
                seed_domain = urlparse(url).netloc
                filtered_links = [
                    link for link in links
                    if self.fetcher.should_crawl_domain(link, seed_domain)
                ]
                
                logger.info(f"Found {len(filtered_links)} links to crawl")
                
                # Queue new URLs
                await self._enqueue_links(filtered_links, job_id, depth + 1, max_depth, url)
            
            # Delete message from queue
            await self._delete_message(receipt_handle)
            
            logger.info(f"Successfully processed {url}")
            
        except Exception as e:
            logger.error(f"Error processing message: {e}", exc_info=True)
            # Don't delete message - it will be retried
    
    async def _delete_message(self, receipt_handle: str):
        """Delete a message from SQS"""
        try:
            async with self.session.client('sqs', region_name=settings.aws_region) as sqs:
                await sqs.delete_message(
                    QueueUrl=self.queue_url,
                    ReceiptHandle=receipt_handle
                )
        except Exception as e:
            logger.error(f"Error deleting message: {e}")
    
    async def _upload_to_s3(self, url: str, html: str, text: str, metadata: dict, job_id: str):
        """Upload crawled content to S3"""
        try:
            # Create S3 key
            parsed = urlparse(url)
            domain = parsed.netloc
            path = parsed.path.strip('/').replace('/', '_') or 'index'
            
            timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
            
            s3_key = f"crawls/{job_id}/{domain}/{path}_{timestamp}.json"
            
            # Prepare document
            document = {
                'url': url,
                'domain': domain,
                'title': metadata.get('title', ''),
                'content_text': text,
                'html': html,
                'crawled_at': datetime.utcnow().isoformat(),
                'metadata': metadata,
                'job_id': job_id
            }
            
            # Upload to S3 (mock mode)
            logger.info(f"[MOCK] Would upload to S3: s3://{settings.s3_bucket_name}/{s3_key}")
            
            # In production, use:
            # async with self.session.client('s3', region_name=settings.aws_region) as s3:
            #     await s3.put_object(
            #         Bucket=settings.s3_bucket_name,
            #         Key=s3_key,
            #         Body=json.dumps(document),
            #         ContentType='application/json'
            #     )
            
        except Exception as e:
            logger.error(f"Error uploading to S3: {e}")
    
    async def _enqueue_links(self, links: list, job_id: str, depth: int, max_depth: int, parent_url: str):
        """Enqueue extracted links to SQS"""
        if not links:
            return
        
        logger.info(f"[MOCK] Would enqueue {len(links)} links at depth {depth}")
        
        # In production, use URLManager or directly enqueue to SQS
        # For now, just log
        
    async def _handle_failure(self, url: str, job_id: str, status_code: int, metadata: dict):
        """Handle failed crawl attempts"""
        error_info = {
            'url': url,
            'job_id': job_id,
            'status_code': status_code,
            'metadata': metadata,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Analyze error type
        if status_code == 429:
            # Rate limited - should back off
            logger.warning(f"Rate limited by server: {url}")
        elif status_code in [403, 401]:
            # Forbidden/Unauthorized - don't retry
            logger.warning(f"Access denied: {url}")
        elif status_code >= 500:
            # Server error - may retry
            logger.warning(f"Server error: {url}")
        
        logger.info(f"[MOCK] Would send to DLQ or retry: {error_info}")
    
    def stop(self):
        """Stop the worker"""
        logger.info("Stopping CrawlerWorker...")
        self.running = False


async def main():
    """Main entry point"""
    worker = CrawlerWorker()
    
    try:
        await worker.initialize()
        await worker.run()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        worker.stop()
        await worker.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
