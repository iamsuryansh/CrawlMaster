from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, HttpUrl, Field


class CrawlRequest(BaseModel):
    """Request to start a crawl job"""
    urls: List[HttpUrl] = Field(..., description="List of seed URLs to crawl")
    max_depth: Optional[int] = Field(None, description="Override max depth from config")
    priority: int = Field(default=5, ge=1, le=10, description="Job priority (1-10)")
    tags: Optional[List[str]] = Field(default=None, description="Tags for filtering")


class CrawlJobResponse(BaseModel):
    """Response after submitting a crawl job"""
    job_id: str
    status: str
    submitted_at: datetime
    urls_queued: int
    estimated_pages: int


class JobStatus(BaseModel):
    """Detailed status of a crawl job"""
    job_id: str
    status: str  # pending, running, completed, failed
    progress: dict = Field(..., description="Progress metrics")
    created_at: datetime
    updated_at: datetime
    errors: Optional[List[dict]] = None


class SearchRequest(BaseModel):
    """Search query for indexed content"""
    query: str = Field(..., min_length=1)
    limit: int = Field(default=10, ge=1, le=100)
    offset: int = Field(default=0, ge=0)
    domains: Optional[List[str]] = None
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None


class SearchResult(BaseModel):
    """Single search result"""
    url: str
    domain: str
    title: str
    content_text: str
    crawled_at: datetime
    metadata: dict
    score: float


class SearchResponse(BaseModel):
    """Search results response"""
    total: int
    results: List[SearchResult]
    took_ms: int


class URLItem(BaseModel):
    """Individual URL item for queue"""
    url: HttpUrl
    depth: int
    parent_url: Optional[str] = None
    job_id: str
    metadata: dict = Field(default_factory=dict)


class PageContent(BaseModel):
    """Crawled page content"""
    url: str
    domain: str
    title: Optional[str] = None
    content_text: str
    html: Optional[str] = None
    crawled_at: datetime
    metadata: dict
    job_id: str
