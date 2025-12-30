import json
import logging
from typing import Dict, List, Any
from datetime import datetime

import boto3
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


def lambda_handler(event, context):
    """
    Lambda function triggered by S3 uploads.
    
    Extracts content and indexes to OpenSearch.
    
    Event structure:
    {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": "bucket-name"},
                    "object": {"key": "object-key"}
                }
            }
        ]
    }
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    indexer = OpenSearchIndexer()
    indexer.initialize()
    
    processed = 0
    failed = 0
    
    for record in event.get('Records', []):
        try:
            bucket = record['s3']['bucket']['name']
            key = record['s3']['object']['key']
            
            logger.info(f"Processing: s3://{bucket}/{key}")
            
            # Get object from S3
            s3_client = boto3.client('s3')
            response = s3_client.get_object(Bucket=bucket, Key=key)
            content = response['Body'].read().decode('utf-8')
            
            # Parse document
            document = json.loads(content)
            
            # Index to OpenSearch
            success = indexer.index_document(document)
            
            if success:
                processed += 1
            else:
                failed += 1
                
        except Exception as e:
            logger.error(f"Error processing record: {e}", exc_info=True)
            failed += 1
    
    logger.info(f"Processed: {processed}, Failed: {failed}")
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'processed': processed,
            'failed': failed
        })
    }


class OpenSearchIndexer:
    """
    Indexes crawled content into AWS OpenSearch.
    
    Features:
    - Bulk indexing
    - Field mappings for full-text search
    - Domain and date filtering
    """
    
    def __init__(self):
        self.client = None
        self.index_name = "crawlmaster-pages"
        
    def initialize(self):
        """Initialize OpenSearch client"""
        try:
            # In production, use opensearch-py with AWS auth
            # from opensearchpy import OpenSearch, RequestsHttpConnection
            # from requests_aws4auth import AWS4Auth
            
            # For now, use mock mode
            logger.info("[MOCK] OpenSearch indexer initialized")
            self.client = None
            
        except Exception as e:
            logger.warning(f"OpenSearch initialization failed: {e}")
            self.client = None
    
    def create_index(self):
        """Create index with proper mappings"""
        index_mapping = {
            "mappings": {
                "properties": {
                    "url": {"type": "keyword"},
                    "domain": {"type": "keyword"},
                    "title": {
                        "type": "text",
                        "fields": {
                            "keyword": {"type": "keyword"}
                        }
                    },
                    "content_text": {
                        "type": "text",
                        "analyzer": "standard"
                    },
                    "crawled_at": {"type": "date"},
                    "job_id": {"type": "keyword"},
                    "metadata": {
                        "properties": {
                            "status_code": {"type": "integer"},
                            "content_length": {"type": "integer"},
                            "load_time_ms": {"type": "integer"}
                        }
                    }
                }
            },
            "settings": {
                "number_of_shards": 2,
                "number_of_replicas": 1,
                "analysis": {
                    "analyzer": {
                        "default": {
                            "type": "standard",
                            "stopwords": "_english_"
                        }
                    }
                }
            }
        }
        
        if not self.client:
            logger.info(f"[MOCK] Would create index: {self.index_name}")
            logger.info(f"[MOCK] Mapping: {json.dumps(index_mapping, indent=2)}")
            return True
        
        try:
            # In production:
            # self.client.indices.create(index=self.index_name, body=index_mapping)
            logger.info(f"Created index: {self.index_name}")
            return True
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            return False
    
    def index_document(self, document: Dict[str, Any]) -> bool:
        """
        Index a single document.
        
        Args:
            document: Document to index
            
        Returns:
            Success status
        """
        try:
            # Prepare document for indexing
            index_doc = {
                'url': document['url'],
                'domain': document['domain'],
                'title': document.get('title', ''),
                'content_text': document.get('content_text', ''),
                'crawled_at': document['crawled_at'],
                'job_id': document['job_id'],
                'metadata': document.get('metadata', {})
            }
            
            if not self.client:
                logger.info(f"[MOCK] Would index document: {document['url']}")
                return True
            
            # In production:
            # self.client.index(
            #     index=self.index_name,
            #     body=index_doc,
            #     id=document['url']  # Use URL as doc ID
            # )
            
            logger.info(f"Indexed: {document['url']}")
            return True
            
        except Exception as e:
            logger.error(f"Error indexing document: {e}")
            return False
    
    def bulk_index(self, documents: List[Dict[str, Any]]) -> int:
        """
        Bulk index multiple documents.
        
        Args:
            documents: List of documents to index
            
        Returns:
            Number of successfully indexed documents
        """
        if not documents:
            return 0
        
        try:
            if not self.client:
                logger.info(f"[MOCK] Would bulk index {len(documents)} documents")
                return len(documents)
            
            # In production, use bulk API:
            # from opensearchpy import helpers
            # 
            # actions = []
            # for doc in documents:
            #     action = {
            #         '_index': self.index_name,
            #         '_id': doc['url'],
            #         '_source': {
            #             'url': doc['url'],
            #             'domain': doc['domain'],
            #             'title': doc.get('title', ''),
            #             'content_text': doc.get('content_text', ''),
            #             'crawled_at': doc['crawled_at'],
            #             'job_id': doc['job_id'],
            #             'metadata': doc.get('metadata', {})
            #         }
            #     }
            #     actions.append(action)
            # 
            # success, failed = helpers.bulk(self.client, actions)
            # return success
            
            logger.info(f"Bulk indexed {len(documents)} documents")
            return len(documents)
            
        except Exception as e:
            logger.error(f"Error in bulk indexing: {e}")
            return 0
    
    def search(self, query: str, filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Search indexed content.
        
        Args:
            query: Search query
            filters: Optional filters (domain, date range, etc.)
            
        Returns:
            Search results
        """
        try:
            # Build OpenSearch query
            search_body = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "multi_match": {
                                    "query": query,
                                    "fields": ["title^2", "content_text"],
                                    "type": "best_fields"
                                }
                            }
                        ]
                    }
                },
                "size": filters.get('limit', 10) if filters else 10,
                "from": filters.get('offset', 0) if filters else 0
            }
            
            # Add filters
            if filters:
                if 'domains' in filters and filters['domains']:
                    search_body['query']['bool']['filter'] = [
                        {"terms": {"domain": filters['domains']}}
                    ]
                
                if 'from_date' in filters or 'to_date' in filters:
                    date_range = {}
                    if 'from_date' in filters:
                        date_range['gte'] = filters['from_date']
                    if 'to_date' in filters:
                        date_range['lte'] = filters['to_date']
                    
                    if not 'filter' in search_body['query']['bool']:
                        search_body['query']['bool']['filter'] = []
                    
                    search_body['query']['bool']['filter'].append({
                        "range": {"crawled_at": date_range}
                    })
            
            if not self.client:
                logger.info(f"[MOCK] Would search: {query}")
                return {
                    'hits': {
                        'total': {'value': 0},
                        'hits': []
                    },
                    'took': 0
                }
            
            # In production:
            # response = self.client.search(index=self.index_name, body=search_body)
            # return response
            
            return {
                'hits': {
                    'total': {'value': 0},
                    'hits': []
                },
                'took': 0
            }
            
        except Exception as e:
            logger.error(f"Error searching: {e}")
            return {
                'hits': {
                    'total': {'value': 0},
                    'hits': []
                },
                'took': 0
            }
