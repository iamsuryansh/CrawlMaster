import json
import logging
from typing import Dict, Any
from datetime import datetime

import boto3
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


class S3StorageService:
    """
    Handles storage of crawled content in Amazon S3.
    
    Partitions data by:
    - Job ID
    - Domain
    - Date (YYYY/MM/DD)
    """
    
    def __init__(self):
        self.s3_client = None
        self.bucket_name = settings.s3_bucket_name
        
    def initialize(self):
        """Initialize S3 client"""
        try:
            self.s3_client = boto3.client('s3', region_name=settings.aws_region)
            logger.info(f"S3 client initialized for bucket: {self.bucket_name}")
        except Exception as e:
            logger.warning(f"S3 initialization failed: {e}")
            self.s3_client = None
    
    def upload_page_content(
        self,
        url: str,
        html: str,
        text: str,
        metadata: Dict[str, Any],
        job_id: str
    ) -> bool:
        """
        Upload crawled page content to S3.
        
        Args:
            url: Page URL
            html: Raw HTML content
            text: Extracted text content
            metadata: Page metadata
            job_id: Crawl job ID
            
        Returns:
            Success status
        """
        try:
            from urllib.parse import urlparse
            
            parsed = urlparse(url)
            domain = parsed.netloc
            path = parsed.path.strip('/').replace('/', '_') or 'index'
            
            # Create partitioned S3 key
            now = datetime.utcnow()
            date_partition = now.strftime('%Y/%m/%d')
            timestamp = now.strftime('%H%M%S')
            
            s3_key = f"crawls/{job_id}/{date_partition}/{domain}/{path}_{timestamp}.json"
            
            # Prepare document
            document = {
                'url': url,
                'domain': domain,
                'title': metadata.get('title', ''),
                'content_text': text,
                'html': html,
                'crawled_at': now.isoformat(),
                'metadata': metadata,
                'job_id': job_id
            }
            
            if not self.s3_client:
                logger.info(f"[MOCK] Would upload to S3: s3://{self.bucket_name}/{s3_key}")
                return True
            
            # Upload to S3
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=s3_key,
                Body=json.dumps(document, indent=2),
                ContentType='application/json',
                Metadata={
                    'job-id': job_id,
                    'domain': domain,
                    'crawled-at': now.isoformat()
                }
            )
            
            logger.info(f"Uploaded to S3: {s3_key}")
            return True
            
        except ClientError as e:
            logger.error(f"S3 upload error: {e}")
            return False
        except Exception as e:
            logger.error(f"Error uploading page content: {e}")
            return False
    
    def get_page_content(self, s3_key: str) -> Dict[str, Any]:
        """
        Retrieve page content from S3.
        
        Args:
            s3_key: S3 object key
            
        Returns:
            Page content document
        """
        try:
            if not self.s3_client:
                logger.warning("[MOCK] S3 retrieval not available in mock mode")
                return {}
            
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=s3_key
            )
            
            content = response['Body'].read().decode('utf-8')
            return json.loads(content)
            
        except ClientError as e:
            logger.error(f"S3 retrieval error: {e}")
            return {}
        except Exception as e:
            logger.error(f"Error retrieving page content: {e}")
            return {}
