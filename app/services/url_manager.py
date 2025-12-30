import asyncio
import json
import hashlib
import logging
from typing import List, Optional, Set
from datetime import datetime
from urllib.parse import urlparse

import boto3
import aioboto3
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


class URLManager:
    """
    Manages URL queue operations with SQS FIFO.
    
    Responsibilities:
    - Enqueue URLs to SQS with deduplication
    - Validate URLs
    - Track queued URLs per job
    """
    
    def __init__(self):
        self.session = aioboto3.Session()
        self.sqs_client = None
        self.queue_url = None
        self.dlq_url = None
        
    async def initialize(self):
        """Initialize SQS clients and get queue URLs"""
        try:
            # Use sync boto3 for initialization
            sqs = boto3.client('sqs', region_name=settings.aws_region)
            
            # Get or create main queue
            try:
                response = sqs.get_queue_url(QueueName=settings.sqs_queue_name)
                self.queue_url = response['QueueUrl']
                logger.info(f"Using existing queue: {self.queue_url}")
            except ClientError as e:
                if e.response['Error']['Code'] == 'AWS.SimpleQueueService.NonExistentQueue':
                    logger.warning(f"Queue {settings.sqs_queue_name} not found. Using mock mode for local development.")
                    self.queue_url = f"mock://{settings.sqs_queue_name}"
                else:
                    raise
            
            # Get or create DLQ
            try:
                response = sqs.get_queue_url(QueueName=settings.sqs_dlq_name)
                self.dlq_url = response['QueueUrl']
            except ClientError as e:
                if e.response['Error']['Code'] == 'AWS.SimpleQueueService.NonExistentQueue':
                    self.dlq_url = f"mock://{settings.sqs_dlq_name}"
                else:
                    raise
                    
        except Exception as e:
            logger.warning(f"SQS initialization failed (expected in local dev): {e}")
            # Use mock URLs for local development
            self.queue_url = f"mock://{settings.sqs_queue_name}"
            self.dlq_url = f"mock://{settings.sqs_dlq_name}"
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.sqs_client:
            await self.sqs_client.close()
    
    def _validate_url(self, url: str) -> bool:
        """Validate URL format"""
        try:
            result = urlparse(url)
            return all([result.scheme in ['http', 'https'], result.netloc])
        except Exception:
            return False
    
    def _generate_dedup_id(self, url: str, job_id: str) -> str:
        """Generate deduplication ID for SQS FIFO"""
        # Create a hash of URL + job_id for deduplication
        content = f"{url}:{job_id}"
        return hashlib.sha256(content.encode()).hexdigest()[:128]  # SQS max 128 chars
    
    def _generate_message_group_id(self, url: str) -> str:
        """Generate message group ID based on domain for FIFO ordering"""
        parsed = urlparse(url)
        domain = parsed.netloc
        return hashlib.md5(domain.encode()).hexdigest()
    
    async def enqueue_urls(
        self,
        urls: List[str],
        job_id: str,
        depth: int,
        max_depth: int,
        parent_url: Optional[str] = None
    ) -> int:
        """
        Enqueue URLs to SQS FIFO queue.
        
        Args:
            urls: List of URLs to enqueue
            job_id: Job identifier
            depth: Current crawl depth
            max_depth: Maximum depth to crawl
            parent_url: URL that linked to these URLs
            
        Returns:
            Number of URLs successfully queued
        """
        if depth > max_depth:
            logger.info(f"Skipping URLs at depth {depth} (max: {max_depth})")
            return 0
        
        queued_count = 0
        
        # In mock mode (local dev), just log
        if self.queue_url and self.queue_url.startswith("mock://"):
            valid_urls = [url for url in urls if self._validate_url(url)]
            logger.info(f"[MOCK] Would queue {len(valid_urls)} URLs for job {job_id} at depth {depth}")
            return len(valid_urls)
        
        try:
            async with self.session.client('sqs', region_name=settings.aws_region) as sqs:
                for url in urls:
                    if not self._validate_url(url):
                        logger.warning(f"Invalid URL skipped: {url}")
                        continue
                    
                    # Prepare message
                    message_body = json.dumps({
                        'url': url,
                        'job_id': job_id,
                        'depth': depth,
                        'max_depth': max_depth,
                        'parent_url': parent_url,
                        'queued_at': datetime.utcnow().isoformat()
                    })
                    
                    try:
                        await sqs.send_message(
                            QueueUrl=self.queue_url,
                            MessageBody=message_body,
                            MessageGroupId=self._generate_message_group_id(url),
                            MessageDeduplicationId=self._generate_dedup_id(url, job_id)
                        )
                        queued_count += 1
                        
                    except ClientError as e:
                        logger.error(f"Failed to queue {url}: {e}")
                        continue
                
                logger.info(f"Queued {queued_count}/{len(urls)} URLs for job {job_id}")
                
        except Exception as e:
            logger.error(f"Error in enqueue_urls: {e}", exc_info=True)
        
        return queued_count
    
    async def get_queue_depth(self) -> int:
        """Get approximate number of messages in queue"""
        if self.queue_url and self.queue_url.startswith("mock://"):
            return 0
        
        try:
            async with self.session.client('sqs', region_name=settings.aws_region) as sqs:
                response = await sqs.get_queue_attributes(
                    QueueUrl=self.queue_url,
                    AttributeNames=['ApproximateNumberOfMessages']
                )
                return int(response['Attributes']['ApproximateNumberOfMessages'])
        except Exception as e:
            logger.error(f"Error getting queue depth: {e}")
            return 0
    
    async def get_dlq_depth(self) -> int:
        """Get approximate number of messages in DLQ"""
        if self.dlq_url and self.dlq_url.startswith("mock://"):
            return 0
        
        try:
            async with self.session.client('sqs', region_name=settings.aws_region) as sqs:
                response = await sqs.get_queue_attributes(
                    QueueUrl=self.dlq_url,
                    AttributeNames=['ApproximateNumberOfMessages']
                )
                return int(response['Attributes']['ApproximateNumberOfMessages'])
        except Exception as e:
            logger.error(f"Error getting DLQ depth: {e}")
            return 0
