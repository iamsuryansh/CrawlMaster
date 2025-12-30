import yaml
from pathlib import Path
from typing import Any, Dict
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from config.yaml"""
    
    config_path: Path = Path(__file__).parent.parent / "config.yaml"
    _config: Dict[str, Any] = {}
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.load_config()
    
    def load_config(self):
        """Load configuration from YAML file"""
        with open(self.config_path, 'r') as f:
            self._config = yaml.safe_load(f)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value using dot notation (e.g., 'crawler_settings.concurrency_limit')"""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        
        return value if value is not None else default
    
    # Project settings
    @property
    def project_name(self) -> str:
        return self.get('project.name', 'CrawlMaster')
    
    @property
    def aws_region(self) -> str:
        return self.get('project.region', 'us-east-1')
    
    # Crawler settings
    @property
    def concurrency_limit(self) -> int:
        return self.get('crawler_settings.concurrency_limit', 50)
    
    @property
    def politeness_delay_ms(self) -> int:
        return self.get('crawler_settings.politeness_delay_ms', 1000)
    
    @property
    def user_agent(self) -> str:
        return self.get('crawler_settings.user_agent', 'CrawlMasterBot/1.0')
    
    @property
    def max_depth(self) -> int:
        return self.get('crawler_settings.max_depth', 3)
    
    @property
    def timeout_seconds(self) -> int:
        return self.get('crawler_settings.timeout_seconds', 30)
    
    @property
    def retry_attempts(self) -> int:
        return self.get('crawler_settings.retry_attempts', 3)
    
    # Redis settings
    @property
    def redis_host(self) -> str:
        return self.get('redis.host', 'localhost')
    
    @property
    def redis_port(self) -> int:
        return self.get('redis.port', 6379)
    
    @property
    def redis_db(self) -> int:
        return self.get('redis.db', 0)
    
    @property
    def redis_ttl_seconds(self) -> int:
        return self.get('redis.ttl_seconds', 86400)
    
    # AWS settings
    @property
    def sqs_queue_name(self) -> str:
        return self.get('aws.sqs_queue_name', 'crawlmaster-queue.fifo')
    
    @property
    def sqs_dlq_name(self) -> str:
        return self.get('aws.sqs_dlq_name', 'crawlmaster-dlq.fifo')
    
    @property
    def s3_bucket_name(self) -> str:
        return self.get('aws.s3_bucket_name', 'crawlmaster-data-lake')
    
    @property
    def opensearch_domain(self) -> str:
        return self.get('aws.opensearch_domain', 'crawlmaster-search')
    
    @property
    def ecs_cluster_name(self) -> str:
        return self.get('aws.ecs_cluster_name', 'crawlmaster-workers')
    
    # Indexing settings
    @property
    def indexing_enabled(self) -> bool:
        return self.get('indexing.enabled', True)
    
    @property
    def indexing_batch_size(self) -> int:
        return self.get('indexing.batch_size', 100)
    
    # Monitoring settings
    @property
    def cloudwatch_enabled(self) -> bool:
        return self.get('monitoring.cloudwatch_enabled', True)
    
    @property
    def metrics_namespace(self) -> str:
        return self.get('monitoring.metrics_namespace', 'CrawlMaster')


settings = Settings()
