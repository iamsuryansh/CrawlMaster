import asyncio
import logging
from typing import Optional, List, Tuple
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright, Browser, Page, TimeoutError
import httpx
from bs4 import BeautifulSoup

from app.config import settings

logger = logging.getLogger(__name__)


class PageFetcher:
    """
    Fetches web pages using Playwright (for JS-heavy sites) or HTTPX (for static sites).
    
    Automatically detects if JavaScript rendering is needed.
    """
    
    def __init__(self, use_playwright: bool = True):
        self.use_playwright = use_playwright
        self.browser: Optional[Browser] = None
        self.httpx_client: Optional[httpx.AsyncClient] = None
        self.timeout_ms = settings.timeout_seconds * 1000
        
    async def initialize(self):
        """Initialize browser or HTTP client"""
        if self.use_playwright:
            try:
                playwright = await async_playwright().start()
                self.browser = await playwright.chromium.launch(
                    headless=True,
                    args=['--no-sandbox', '--disable-setuid-sandbox']
                )
                logger.info("Playwright browser initialized")
            except Exception as e:
                logger.error(f"Failed to initialize Playwright: {e}")
                logger.info("Falling back to HTTPX")
                self.use_playwright = False
        
        if not self.use_playwright or not self.browser:
            self.httpx_client = httpx.AsyncClient(
                timeout=settings.timeout_seconds,
                follow_redirects=True,
                headers={'User-Agent': settings.user_agent}
            )
            logger.info("HTTPX client initialized")
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.browser:
            await self.browser.close()
        if self.httpx_client:
            await self.httpx_client.aclose()
    
    async def fetch(self, url: str) -> Tuple[Optional[str], Optional[str], int, dict]:
        """
        Fetch a web page.
        
        Args:
            url: The URL to fetch
            
        Returns:
            Tuple of (html_content, text_content, status_code, metadata)
        """
        if self.use_playwright and self.browser:
            return await self._fetch_with_playwright(url)
        else:
            return await self._fetch_with_httpx(url)
    
    async def _fetch_with_playwright(self, url: str) -> Tuple[Optional[str], Optional[str], int, dict]:
        """Fetch using Playwright for JavaScript rendering"""
        page: Optional[Page] = None
        
        try:
            context = await self.browser.new_context(
                user_agent=settings.user_agent,
                viewport={'width': 1920, 'height': 1080}
            )
            
            page = await context.new_page()
            
            # Track performance
            start_time = asyncio.get_event_loop().time()
            
            # Navigate to page
            response = await page.goto(url, timeout=self.timeout_ms, wait_until='networkidle')
            
            if not response:
                logger.error(f"No response for {url}")
                return None, None, 0, {}
            
            status_code = response.status
            
            # Wait for page to be ready
            await page.wait_for_load_state('networkidle', timeout=self.timeout_ms)
            
            # Get content
            html_content = await page.content()
            text_content = await page.evaluate('document.body.innerText')
            
            # Get title
            title = await page.title()
            
            # Calculate load time
            load_time_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)
            
            metadata = {
                'status_code': status_code,
                'content_length': len(html_content),
                'load_time_ms': load_time_ms,
                'title': title,
                'method': 'playwright'
            }
            
            await context.close()
            
            logger.info(f"Fetched {url} - {status_code} - {load_time_ms}ms")
            return html_content, text_content, status_code, metadata
            
        except TimeoutError:
            logger.error(f"Timeout fetching {url}")
            return None, None, 408, {'error': 'timeout'}
            
        except Exception as e:
            logger.error(f"Error fetching {url} with Playwright: {e}")
            return None, None, 500, {'error': str(e)}
            
        finally:
            if page:
                await page.close()
    
    async def _fetch_with_httpx(self, url: str) -> Tuple[Optional[str], Optional[str], int, dict]:
        """Fetch using HTTPX for static pages"""
        try:
            start_time = asyncio.get_event_loop().time()
            
            response = await self.httpx_client.get(url)
            
            status_code = response.status_code
            html_content = response.text
            
            # Extract text using BeautifulSoup
            soup = BeautifulSoup(html_content, 'lxml')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            text_content = soup.get_text(separator=' ', strip=True)
            title = soup.title.string if soup.title else None
            
            load_time_ms = int((asyncio.get_event_loop().time() - start_time) * 1000)
            
            metadata = {
                'status_code': status_code,
                'content_length': len(html_content),
                'load_time_ms': load_time_ms,
                'title': title,
                'method': 'httpx'
            }
            
            logger.info(f"Fetched {url} - {status_code} - {load_time_ms}ms")
            return html_content, text_content, status_code, metadata
            
        except httpx.TimeoutException:
            logger.error(f"Timeout fetching {url}")
            return None, None, 408, {'error': 'timeout'}
            
        except Exception as e:
            logger.error(f"Error fetching {url} with HTTPX: {e}")
            return None, None, 500, {'error': str(e)}
    
    async def extract_links(self, html: str, base_url: str) -> List[str]:
        """
        Extract all links from HTML content.
        
        Args:
            html: HTML content
            base_url: Base URL for resolving relative links
            
        Returns:
            List of absolute URLs
        """
        try:
            soup = BeautifulSoup(html, 'lxml')
            links = []
            
            for a_tag in soup.find_all('a', href=True):
                href = a_tag['href']
                
                # Skip javascript:, mailto:, tel:, etc.
                if href.startswith(('javascript:', 'mailto:', 'tel:', '#')):
                    continue
                
                # Convert to absolute URL
                absolute_url = urljoin(base_url, href)
                
                # Only include http/https URLs
                if absolute_url.startswith(('http://', 'https://')):
                    links.append(absolute_url)
            
            # Remove duplicates while preserving order
            seen = set()
            unique_links = []
            for link in links:
                if link not in seen:
                    seen.add(link)
                    unique_links.append(link)
            
            logger.debug(f"Extracted {len(unique_links)} unique links from {base_url}")
            return unique_links
            
        except Exception as e:
            logger.error(f"Error extracting links: {e}")
            return []
    
    def should_crawl_domain(self, url: str, seed_domain: Optional[str] = None) -> bool:
        """
        Determine if a URL should be crawled based on domain rules.
        
        Args:
            url: URL to check
            seed_domain: Original seed domain (None = allow all domains)
            
        Returns:
            True if URL should be crawled
        """
        try:
            parsed = urlparse(url)
            
            # Skip non-http protocols
            if parsed.scheme not in ['http', 'https']:
                return False
            
            # If seed_domain is specified, only crawl same domain
            if seed_domain:
                url_domain = parsed.netloc
                return url_domain == seed_domain or url_domain.endswith(f'.{seed_domain}')
            
            return True
            
        except Exception:
            return False
