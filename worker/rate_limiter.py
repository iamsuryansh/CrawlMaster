import time
import logging
from typing import Optional
from urllib.parse import urlparse

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Redis-based rate limiter implementing politeness delays per domain.
    
    Uses Redis to track last access time for each domain to ensure
    we respect the politeness_delay_ms setting.
    """
    
    def __init__(self):
        self.redis: Optional[aioredis.Redis] = None
        self.politeness_delay_ms = settings.politeness_delay_ms
        
    async def initialize(self):
        """Initialize Redis connection"""
        try:
            self.redis = await aioredis.from_url(
                f"redis://{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis.ping()
            logger.info("RateLimiter: Redis connection established")
        except Exception as e:
            logger.warning(f"RateLimiter: Redis connection failed (using local mode): {e}")
            self.redis = None
    
    async def cleanup(self):
        """Cleanup Redis connection"""
        if self.redis:
            await self.redis.close()
    
    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL"""
        parsed = urlparse(url)
        return parsed.netloc
    
    async def wait_if_needed(self, url: str) -> float:
        """
        Check rate limit and wait if necessary.
        
        Args:
            url: The URL being accessed
            
        Returns:
            Time waited in seconds
        """
        domain = self._extract_domain(url)
        
        if not domain:
            logger.warning(f"Could not extract domain from URL: {url}")
            return 0.0
        
        if not self.redis:
            # Local mode - just apply a simple delay
            delay_seconds = self.politeness_delay_ms / 1000.0
            await self._async_sleep(delay_seconds)
            return delay_seconds
        
        try:
            # Get last access time for this domain
            key = f"rate_limit:domain:{domain}"
            last_access_ms = await self.redis.get(key)
            
            current_time_ms = int(time.time() * 1000)
            
            if last_access_ms:
                last_access_ms = int(last_access_ms)
                time_since_last_ms = current_time_ms - last_access_ms
                
                if time_since_last_ms < self.politeness_delay_ms:
                    # Need to wait
                    wait_ms = self.politeness_delay_ms - time_since_last_ms
                    wait_seconds = wait_ms / 1000.0
                    
                    logger.debug(f"Rate limiting {domain}: waiting {wait_seconds:.2f}s")
                    await self._async_sleep(wait_seconds)
                    
                    # Update last access time
                    current_time_ms = int(time.time() * 1000)
                    await self.redis.set(key, current_time_ms, ex=3600)  # Expire after 1 hour
                    
                    return wait_seconds
            
            # Update last access time
            await self.redis.set(key, current_time_ms, ex=3600)
            return 0.0
            
        except Exception as e:
            logger.error(f"Error in rate limiter: {e}")
            # Fallback to simple delay
            delay_seconds = self.politeness_delay_ms / 1000.0
            await self._async_sleep(delay_seconds)
            return delay_seconds
    
    async def _async_sleep(self, seconds: float):
        """Async sleep helper"""
        import asyncio
        await asyncio.sleep(seconds)


class URLDeduplicator:
    """
    Redis-based URL deduplication using Bloom filter approximation.
    
    Prevents the same URL from being crawled multiple times within
    the TTL window (default 24 hours).
    """
    
    def __init__(self):
        self.redis: Optional[aioredis.Redis] = None
        self.ttl_seconds = settings.redis_ttl_seconds
        
    async def initialize(self):
        """Initialize Redis connection"""
        try:
            self.redis = await aioredis.from_url(
                f"redis://{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
                encoding="utf-8",
                decode_responses=True
            )
            await self.redis.ping()
            logger.info("URLDeduplicator: Redis connection established")
        except Exception as e:
            logger.warning(f"URLDeduplicator: Redis connection failed (using local mode): {e}")
            self.redis = None
            self._local_cache = set()
    
    async def cleanup(self):
        """Cleanup Redis connection"""
        if self.redis:
            await self.redis.close()
    
    async def is_duplicate(self, url: str, job_id: str) -> bool:
        """
        Check if URL has been crawled recently.
        
        Args:
            url: The URL to check
            job_id: The job ID (for scoping)
            
        Returns:
            True if URL is a duplicate, False otherwise
        """
        key = f"crawled:{job_id}:{url}"
        
        if not self.redis:
            # Local mode using in-memory set
            if not hasattr(self, '_local_cache'):
                self._local_cache = set()
            
            if key in self._local_cache:
                return True
            
            self._local_cache.add(key)
            return False
        
        try:
            # Check if key exists
            exists = await self.redis.exists(key)
            
            if exists:
                logger.debug(f"Duplicate URL detected: {url}")
                return True
            
            # Mark as crawled
            await self.redis.set(key, "1", ex=self.ttl_seconds)
            return False
            
        except Exception as e:
            logger.error(f"Error in deduplicator: {e}")
            return False  # On error, allow the URL (fail open)
    
    async def mark_as_crawled(self, url: str, job_id: str):
        """
        Mark a URL as crawled.
        
        Args:
            url: The URL that was crawled
            job_id: The job ID
        """
        key = f"crawled:{job_id}:{url}"
        
        if not self.redis:
            if not hasattr(self, '_local_cache'):
                self._local_cache = set()
            self._local_cache.add(key)
            return
        
        try:
            await self.redis.set(key, "1", ex=self.ttl_seconds)
        except Exception as e:
            logger.error(f"Error marking URL as crawled: {e}")
    
    async def get_crawled_count(self, job_id: str) -> int:
        """
        Get count of crawled URLs for a job.
        
        Args:
            job_id: The job ID
            
        Returns:
            Number of URLs crawled for this job
        """
        if not self.redis:
            return len(getattr(self, '_local_cache', set()))
        
        try:
            # Count keys matching pattern
            cursor = 0
            count = 0
            pattern = f"crawled:{job_id}:*"
            
            while True:
                cursor, keys = await self.redis.scan(cursor, match=pattern, count=100)
                count += len(keys)
                if cursor == 0:
                    break
            
            return count
            
        except Exception as e:
            logger.error(f"Error getting crawled count: {e}")
            return 0
