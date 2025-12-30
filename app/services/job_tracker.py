import uuid
import logging
from typing import Optional, List
from datetime import datetime

import redis.asyncio as aioredis

from app.config import settings
from app.models import JobStatus

logger = logging.getLogger(__name__)


class JobTracker:
    """
    Tracks crawl job status and progress using Redis.
    
    Stores:
    - Job metadata
    - Progress counters
    - Error logs
    """
    
    def __init__(self):
        self.redis: Optional[aioredis.Redis] = None
        
    async def initialize(self):
        """Initialize Redis connection"""
        try:
            self.redis = await aioredis.from_url(
                f"redis://{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis.ping()
            logger.info("Redis connection established")
        except Exception as e:
            logger.warning(f"Redis connection failed (using mock mode): {e}")
            self.redis = None
    
    async def cleanup(self):
        """Cleanup Redis connection"""
        if self.redis:
            await self.redis.close()
    
    async def create_job(
        self,
        urls: List[str],
        max_depth: int,
        priority: int,
        tags: Optional[List[str]] = None
    ) -> str:
        """
        Create a new crawl job.
        
        Returns:
            job_id: Unique job identifier
        """
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        
        job_data = {
            'job_id': job_id,
            'status': 'pending',
            'seed_urls': ','.join(urls),
            'max_depth': max_depth,
            'priority': priority,
            'tags': ','.join(tags) if tags else '',
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
            'urls_crawled': 0,
            'urls_failed': 0,
            'urls_queued': len(urls)
        }
        
        if self.redis:
            try:
                # Store job metadata
                await self.redis.hset(f"job:{job_id}", mapping=job_data)
                
                # Add to active jobs set
                await self.redis.sadd("jobs:active", job_id)
                
                # Set expiration (30 days)
                await self.redis.expire(f"job:{job_id}", 30 * 24 * 60 * 60)
                
                logger.info(f"Created job {job_id}")
            except Exception as e:
                logger.error(f"Error creating job in Redis: {e}")
        else:
            logger.info(f"[MOCK] Created job {job_id}")
        
        return job_id
    
    async def get_job_status(self, job_id: str) -> Optional[JobStatus]:
        """Get detailed job status"""
        if self.redis:
            try:
                job_data = await self.redis.hgetall(f"job:{job_id}")
                
                if not job_data:
                    return None
                
                # Get error logs
                errors = await self.redis.lrange(f"job:{job_id}:errors", 0, 9)
                error_list = [eval(e) for e in errors] if errors else []
                
                return JobStatus(
                    job_id=job_id,
                    status=job_data.get('status', 'unknown'),
                    progress={
                        'urls_crawled': int(job_data.get('urls_crawled', 0)),
                        'urls_failed': int(job_data.get('urls_failed', 0)),
                        'urls_queued': int(job_data.get('urls_queued', 0)),
                        'success_rate': self._calculate_success_rate(job_data)
                    },
                    created_at=datetime.fromisoformat(job_data['created_at']),
                    updated_at=datetime.fromisoformat(job_data['updated_at']),
                    errors=error_list
                )
                
            except Exception as e:
                logger.error(f"Error getting job status: {e}")
                return None
        else:
            # Mock response for local dev
            return JobStatus(
                job_id=job_id,
                status='pending',
                progress={
                    'urls_crawled': 0,
                    'urls_failed': 0,
                    'urls_queued': 0,
                    'success_rate': 0.0
                },
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                errors=[]
            )
    
    async def get_job_created_at(self, job_id: str) -> datetime:
        """Get job creation timestamp"""
        if self.redis:
            try:
                created_at = await self.redis.hget(f"job:{job_id}", 'created_at')
                return datetime.fromisoformat(created_at) if created_at else datetime.utcnow()
            except Exception:
                return datetime.utcnow()
        return datetime.utcnow()
    
    async def update_job_progress(
        self,
        job_id: str,
        urls_crawled: int = 0,
        urls_failed: int = 0
    ):
        """Update job progress counters"""
        if self.redis:
            try:
                await self.redis.hincrby(f"job:{job_id}", 'urls_crawled', urls_crawled)
                await self.redis.hincrby(f"job:{job_id}", 'urls_failed', urls_failed)
                await self.redis.hset(f"job:{job_id}", 'updated_at', datetime.utcnow().isoformat())
            except Exception as e:
                logger.error(f"Error updating job progress: {e}")
    
    async def add_job_error(self, job_id: str, error: dict):
        """Add error to job's error log"""
        if self.redis:
            try:
                await self.redis.lpush(f"job:{job_id}:errors", str(error))
                await self.redis.ltrim(f"job:{job_id}:errors", 0, 99)  # Keep last 100 errors
            except Exception as e:
                logger.error(f"Error adding job error: {e}")
    
    async def complete_job(self, job_id: str):
        """Mark job as completed"""
        if self.redis:
            try:
                await self.redis.hset(f"job:{job_id}", 'status', 'completed')
                await self.redis.hset(f"job:{job_id}", 'updated_at', datetime.utcnow().isoformat())
                await self.redis.srem("jobs:active", job_id)
            except Exception as e:
                logger.error(f"Error completing job: {e}")
    
    async def get_total_jobs(self) -> int:
        """Get total number of jobs"""
        if self.redis:
            try:
                # Count all job keys
                cursor = 0
                count = 0
                while True:
                    cursor, keys = await self.redis.scan(cursor, match="job:*", count=100)
                    # Filter out error keys
                    job_keys = [k for k in keys if not k.endswith(':errors')]
                    count += len(job_keys)
                    if cursor == 0:
                        break
                return count
            except Exception as e:
                logger.error(f"Error getting total jobs: {e}")
                return 0
        return 0
    
    async def get_active_jobs(self) -> int:
        """Get number of active jobs"""
        if self.redis:
            try:
                return await self.redis.scard("jobs:active")
            except Exception as e:
                logger.error(f"Error getting active jobs: {e}")
                return 0
        return 0
    
    def _calculate_success_rate(self, job_data: dict) -> float:
        """Calculate success rate from job data"""
        crawled = int(job_data.get('urls_crawled', 0))
        failed = int(job_data.get('urls_failed', 0))
        
        total = crawled + failed
        if total == 0:
            return 0.0
        
        return round((crawled / total) * 100, 2)
