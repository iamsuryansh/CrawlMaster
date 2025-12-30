import logging
from typing import Dict, Any, Optional
from datetime import datetime

import boto3
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


class CloudWatchMetrics:
    """
    Publishes custom metrics to AWS CloudWatch.
    
    Tracks:
    - Crawl success/failure rates
    - Average latency per domain
    - Queue depths
    - Worker utilization
    """
    
    def __init__(self):
        self.cloudwatch = None
        self.namespace = settings.metrics_namespace
        self.enabled = settings.cloudwatch_enabled
        
        if self.enabled:
            try:
                self.cloudwatch = boto3.client('cloudwatch', region_name=settings.aws_region)
                logger.info("CloudWatch metrics enabled")
            except Exception as e:
                logger.warning(f"CloudWatch initialization failed: {e}")
                self.cloudwatch = None
    
    def put_metric(
        self,
        metric_name: str,
        value: float,
        unit: str = 'Count',
        dimensions: Optional[Dict[str, str]] = None
    ):
        """
        Publish a single metric to CloudWatch.
        
        Args:
            metric_name: Name of the metric
            value: Metric value
            unit: Unit (Count, Seconds, Percent, etc.)
            dimensions: Optional dimensions for filtering
        """
        if not self.cloudwatch:
            logger.debug(f"[MOCK] Metric: {metric_name} = {value} {unit}")
            return
        
        try:
            metric_data = {
                'MetricName': metric_name,
                'Value': value,
                'Unit': unit,
                'Timestamp': datetime.utcnow()
            }
            
            if dimensions:
                metric_data['Dimensions'] = [
                    {'Name': k, 'Value': v} for k, v in dimensions.items()
                ]
            
            self.cloudwatch.put_metric_data(
                Namespace=self.namespace,
                MetricData=[metric_data]
            )
            
        except ClientError as e:
            logger.error(f"Error publishing metric: {e}")
    
    def record_crawl_success(self, domain: str, latency_ms: int):
        """Record successful crawl"""
        self.put_metric('CrawlSuccess', 1.0, dimensions={'Domain': domain})
        self.put_metric('CrawlLatency', latency_ms, unit='Milliseconds', dimensions={'Domain': domain})
    
    def record_crawl_failure(self, domain: str, error_type: str):
        """Record failed crawl"""
        self.put_metric('CrawlFailure', 1.0, dimensions={'Domain': domain, 'ErrorType': error_type})
    
    def record_queue_depth(self, queue_name: str, depth: int):
        """Record queue depth"""
        self.put_metric('QueueDepth', depth, dimensions={'Queue': queue_name})
    
    def record_worker_count(self, count: int):
        """Record active worker count"""
        self.put_metric('ActiveWorkers', count)


class DLQHandler:
    """
    Handles Dead Letter Queue (DLQ) processing.
    
    Analyzes failed messages and decides:
    - Whether to retry
    - Whether to rotate User-Agent
    - Whether to back off domain
    """
    
    def __init__(self):
        self.sqs_client = None
        self.dlq_url = None
        
        try:
            self.sqs_client = boto3.client('sqs', region_name=settings.aws_region)
            
            # Get DLQ URL
            response = self.sqs_client.get_queue_url(QueueName=settings.sqs_dlq_name)
            self.dlq_url = response['QueueUrl']
            logger.info(f"DLQ handler initialized: {self.dlq_url}")
            
        except Exception as e:
            logger.warning(f"DLQ handler initialization failed: {e}")
            self.sqs_client = None
    
    def analyze_failure(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze a failed message to determine action.
        
        Args:
            message: Failed message from DLQ
            
        Returns:
            Analysis with recommended action
        """
        try:
            import json
            body = json.loads(message['Body'])
            
            url = body.get('url', '')
            status_code = body.get('status_code', 0)
            error_type = body.get('error_type', 'unknown')
            
            analysis = {
                'url': url,
                'status_code': status_code,
                'error_type': error_type,
                'action': 'discard',
                'reason': ''
            }
            
            # Determine action based on error
            if status_code == 429:
                # Rate limited - should retry with longer delay
                analysis['action'] = 'retry'
                analysis['reason'] = 'Rate limited, retry with backoff'
                analysis['backoff_seconds'] = 300  # 5 minutes
                
            elif status_code in [403, 401]:
                # Forbidden - try rotating User-Agent
                analysis['action'] = 'retry_with_rotation'
                analysis['reason'] = 'Access denied, rotate User-Agent'
                
            elif status_code >= 500:
                # Server error - may be temporary
                analysis['action'] = 'retry'
                analysis['reason'] = 'Server error, may be temporary'
                analysis['backoff_seconds'] = 60
                
            elif status_code == 404:
                # Not found - don't retry
                analysis['action'] = 'discard'
                analysis['reason'] = 'Page not found'
                
            elif error_type == 'timeout':
                # Timeout - retry once
                receive_count = int(message.get('Attributes', {}).get('ApproximateReceiveCount', 0))
                if receive_count < 2:
                    analysis['action'] = 'retry'
                    analysis['reason'] = 'Timeout, retry once'
                else:
                    analysis['action'] = 'discard'
                    analysis['reason'] = 'Multiple timeouts, giving up'
            
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing failure: {e}")
            return {'action': 'discard', 'reason': str(e)}
    
    def process_dlq_messages(self, max_messages: int = 10) -> int:
        """
        Process messages from DLQ.
        
        Args:
            max_messages: Maximum messages to process
            
        Returns:
            Number of messages processed
        """
        if not self.sqs_client or not self.dlq_url:
            logger.warning("DLQ processing not available")
            return 0
        
        processed = 0
        
        try:
            response = self.sqs_client.receive_message(
                QueueUrl=self.dlq_url,
                MaxNumberOfMessages=max_messages,
                AttributeNames=['All']
            )
            
            messages = response.get('Messages', [])
            
            for message in messages:
                analysis = self.analyze_failure(message)
                
                logger.info(f"DLQ Analysis: {analysis}")
                
                if analysis['action'] == 'retry':
                    # Re-queue to main queue
                    # (Implementation would send to main queue)
                    logger.info(f"Would retry: {analysis['url']}")
                
                elif analysis['action'] == 'retry_with_rotation':
                    # Re-queue with different User-Agent
                    logger.info(f"Would retry with rotation: {analysis['url']}")
                
                else:
                    # Discard
                    logger.info(f"Discarding: {analysis['url']} - {analysis['reason']}")
                
                # Delete from DLQ
                self.sqs_client.delete_message(
                    QueueUrl=self.dlq_url,
                    ReceiptHandle=message['ReceiptHandle']
                )
                
                processed += 1
            
            return processed
            
        except Exception as e:
            logger.error(f"Error processing DLQ: {e}")
            return processed


class DashboardManager:
    """
    Creates CloudWatch dashboards for monitoring.
    """
    
    def __init__(self):
        self.cloudwatch = None
        
        try:
            self.cloudwatch = boto3.client('cloudwatch', region_name=settings.aws_region)
            logger.info("Dashboard manager initialized")
        except Exception as e:
            logger.warning(f"Dashboard manager initialization failed: {e}")
            self.cloudwatch = None
    
    def create_main_dashboard(self):
        """Create the main CrawlMaster dashboard"""
        if not self.cloudwatch:
            logger.info("[MOCK] Would create CloudWatch dashboard")
            return
        
        dashboard_body = {
            "widgets": [
                {
                    "type": "metric",
                    "properties": {
                        "metrics": [
                            [settings.metrics_namespace, "CrawlSuccess"],
                            [".", "CrawlFailure"]
                        ],
                        "period": 300,
                        "stat": "Sum",
                        "region": settings.aws_region,
                        "title": "Crawl Success vs Failure"
                    }
                },
                {
                    "type": "metric",
                    "properties": {
                        "metrics": [
                            [settings.metrics_namespace, "CrawlLatency", {"stat": "Average"}]
                        ],
                        "period": 300,
                        "stat": "Average",
                        "region": settings.aws_region,
                        "title": "Average Crawl Latency"
                    }
                },
                {
                    "type": "metric",
                    "properties": {
                        "metrics": [
                            [settings.metrics_namespace, "QueueDepth", {"Queue": "main"}],
                            ["...", {"Queue": "dlq"}]
                        ],
                        "period": 60,
                        "stat": "Average",
                        "region": settings.aws_region,
                        "title": "Queue Depth"
                    }
                },
                {
                    "type": "metric",
                    "properties": {
                        "metrics": [
                            [settings.metrics_namespace, "ActiveWorkers"]
                        ],
                        "period": 60,
                        "stat": "Average",
                        "region": settings.aws_region,
                        "title": "Active Workers"
                    }
                }
            ]
        }
        
        try:
            self.cloudwatch.put_dashboard(
                DashboardName=f"{settings.project_name}-Dashboard",
                DashboardBody=str(dashboard_body)
            )
            logger.info("Dashboard created successfully")
        except Exception as e:
            logger.error(f"Error creating dashboard: {e}")
