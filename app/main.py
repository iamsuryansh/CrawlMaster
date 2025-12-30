from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.config import settings
from app.models import (
    CrawlRequest, CrawlJobResponse, JobStatus,
    SearchRequest, SearchResponse
)
from app.services.url_manager import URLManager
from app.services.job_tracker import JobTracker
from app.services.search_service import SearchService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic"""
    logger.info(f"Starting {settings.project_name} API")
    
    # Initialize services
    app.state.url_manager = URLManager()
    app.state.job_tracker = JobTracker()
    app.state.search_service = SearchService()
    
    await app.state.url_manager.initialize()
    await app.state.job_tracker.initialize()
    
    yield
    
    # Cleanup
    logger.info("Shutting down API")
    await app.state.url_manager.cleanup()
    await app.state.job_tracker.cleanup()


app = FastAPI(
    title=settings.project_name,
    description="Distributed web crawling engine with full-text search",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": settings.project_name,
        "status": "healthy",
        "version": "1.0.0"
    }


@app.post("/crawl/submit", response_model=CrawlJobResponse)
async def submit_crawl_job(request: CrawlRequest):
    """
    Submit a new crawl job with seed URLs.
    
    The system will:
    1. Create a unique job ID
    2. Validate and deduplicate URLs
    3. Queue URLs to SQS FIFO queue
    4. Return job tracking information
    """
    try:
        url_manager: URLManager = app.state.url_manager
        job_tracker: JobTracker = app.state.job_tracker
        
        # Create job
        job_id = await job_tracker.create_job(
            urls=[str(url) for url in request.urls],
            max_depth=request.max_depth or settings.max_depth,
            priority=request.priority,
            tags=request.tags
        )
        
        # Queue URLs
        urls_queued = await url_manager.enqueue_urls(
            urls=[str(url) for url in request.urls],
            job_id=job_id,
            depth=0,
            max_depth=request.max_depth or settings.max_depth
        )
        
        # Estimate total pages (rough approximation based on depth)
        max_depth = request.max_depth or settings.max_depth
        estimated_pages = len(request.urls) * (10 ** max_depth)  # Rough estimate
        
        return CrawlJobResponse(
            job_id=job_id,
            status="pending",
            submitted_at=await job_tracker.get_job_created_at(job_id),
            urls_queued=urls_queued,
            estimated_pages=min(estimated_pages, 1000000)  # Cap estimate
        )
        
    except Exception as e:
        logger.error(f"Error submitting crawl job: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/crawl/status/{job_id}", response_model=JobStatus)
async def get_job_status(job_id: str):
    """
    Get the current status and progress of a crawl job.
    
    Returns:
    - URLs crawled
    - Success/failure counts
    - Time elapsed
    - Error details
    """
    try:
        job_tracker: JobTracker = app.state.job_tracker
        
        status = await job_tracker.get_job_status(job_id)
        
        if not status:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        return status
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting job status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/search", response_model=SearchResponse)
async def search_content(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    domain: str = Query(None, description="Filter by domain")
):
    """
    Search indexed content in OpenSearch.
    
    Supports:
    - Full-text search
    - Domain filtering
    - Pagination
    - Relevance ranking
    """
    try:
        search_service: SearchService = app.state.search_service
        
        search_req = SearchRequest(
            query=q,
            limit=limit,
            offset=offset,
            domains=[domain] if domain else None
        )
        
        results = await search_service.search(search_req)
        return results
        
    except Exception as e:
        logger.error(f"Error searching content: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/metrics")
async def get_metrics():
    """
    Get system-wide metrics.
    
    Returns:
    - Total jobs processed
    - Active workers
    - Queue depth
    - Success rate
    """
    try:
        job_tracker: JobTracker = app.state.job_tracker
        url_manager: URLManager = app.state.url_manager
        
        metrics = {
            "total_jobs": await job_tracker.get_total_jobs(),
            "active_jobs": await job_tracker.get_active_jobs(),
            "queue_depth": await url_manager.get_queue_depth(),
            "dlq_depth": await url_manager.get_dlq_depth(),
        }
        
        return metrics
        
    except Exception as e:
        logger.error(f"Error getting metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
