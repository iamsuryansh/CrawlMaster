from aws_cdk import (
    Stack,
    Duration,
    RemovalPolicy,
    aws_ec2 as ec2,
    aws_ecs as ecs,
    aws_sqs as sqs,
    aws_s3 as s3,
    aws_opensearchservice as opensearch,
    aws_iam as iam,
    aws_logs as logs,
    aws_lambda as lambda_,
    aws_lambda_event_sources as lambda_event_sources,
    aws_elasticache as elasticache,
    aws_applicationautoscaling as appscaling,
)
from constructs import Construct

from app.config import settings


class CrawlerStack(Stack):
    """
    AWS CDK Stack for CrawlMaster infrastructure.
    
    Creates:
    - VPC with public/private subnets
    - SQS FIFO queues (main + DLQ)
    - S3 bucket for data lake
    - ECS Fargate cluster for workers
    - ElastiCache Redis for rate limiting
    - OpenSearch for indexing
    - Lambda for S3 -> OpenSearch pipeline
    """
    
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        
        # VPC
        self.vpc = self._create_vpc()
        
        # Redis
        self.redis = self._create_redis()
        
        # SQS Queues
        self.main_queue, self.dlq = self._create_queues()
        
        # S3 Bucket
        self.bucket = self._create_s3_bucket()
        
        # OpenSearch
        self.opensearch_domain = self._create_opensearch()
        
        # ECS Cluster & Service
        self.cluster = self._create_ecs_cluster()
        self.worker_service = self._create_worker_service()
        
        # Auto-scaling
        self._configure_autoscaling()
        
        # Lambda Indexer
        self.indexer_lambda = self._create_indexer_lambda()
    
    def _create_vpc(self) -> ec2.Vpc:
        """Create VPC with public and private subnets"""
        vpc = ec2.Vpc(
            self,
            "CrawlerVPC",
            max_azs=2,
            cidr=settings.get('infrastructure.vpc_cidr', '10.0.0.0/16'),
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                )
            ],
            nat_gateways=1  # Cost optimization: single NAT gateway
        )
        
        return vpc
    
    def _create_redis(self) -> elasticache.CfnCacheCluster:
        """Create ElastiCache Redis for rate limiting and deduplication"""
        # Security group for Redis
        redis_sg = ec2.SecurityGroup(
            self,
            "RedisSG",
            vpc=self.vpc,
            description="Security group for Redis cluster",
            allow_all_outbound=True
        )
        
        redis_sg.add_ingress_rule(
            peer=ec2.Peer.ipv4(self.vpc.vpc_cidr_block),
            connection=ec2.Port.tcp(6379),
            description="Allow Redis from VPC"
        )
        
        # Subnet group
        subnet_group = elasticache.CfnSubnetGroup(
            self,
            "RedisSubnetGroup",
            description="Subnet group for Redis",
            subnet_ids=[subnet.subnet_id for subnet in self.vpc.private_subnets]
        )
        
        # Redis cluster
        redis = elasticache.CfnCacheCluster(
            self,
            "RedisCluster",
            cache_node_type="cache.t3.micro",
            engine="redis",
            num_cache_nodes=1,
            vpc_security_group_ids=[redis_sg.security_group_id],
            cache_subnet_group_name=subnet_group.ref
        )
        
        return redis
    
    def _create_queues(self) -> tuple:
        """Create SQS FIFO queue and DLQ"""
        # Dead Letter Queue
        dlq = sqs.Queue(
            self,
            "CrawlerDLQ",
            queue_name=settings.sqs_dlq_name,
            fifo=True,
            content_based_deduplication=True,
            retention_period=Duration.days(14)
        )
        
        # Main Queue
        main_queue = sqs.Queue(
            self,
            "CrawlerQueue",
            queue_name=settings.sqs_queue_name,
            fifo=True,
            content_based_deduplication=True,
            visibility_timeout=Duration.minutes(5),
            retention_period=Duration.days(7),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=dlq
            )
        )
        
        return main_queue, dlq
    
    def _create_s3_bucket(self) -> s3.Bucket:
        """Create S3 bucket for data lake"""
        bucket = s3.Bucket(
            self,
            "CrawlerDataLake",
            bucket_name=settings.s3_bucket_name,
            versioned=False,
            removal_policy=RemovalPolicy.RETAIN,
            auto_delete_objects=False,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="TransitionToIA",
                    transitions=[
                        s3.Transition(
                            storage_class=s3.StorageClass.INFREQUENT_ACCESS,
                            transition_after=Duration.days(30)
                        ),
                        s3.Transition(
                            storage_class=s3.StorageClass.GLACIER,
                            transition_after=Duration.days(90)
                        )
                    ]
                )
            ]
        )
        
        return bucket
    
    def _create_opensearch(self) -> opensearch.Domain:
        """Create OpenSearch domain for indexing"""
        domain = opensearch.Domain(
            self,
            "CrawlerSearch",
            version=opensearch.EngineVersion.OPENSEARCH_2_11,
            domain_name=settings.opensearch_domain,
            vpc=self.vpc,
            vpc_subnets=[ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)],
            capacity=opensearch.CapacityConfig(
                data_node_instance_type="t3.small.search",
                data_nodes=2
            ),
            ebs=opensearch.EbsOptions(
                volume_size=20,
                volume_type=ec2.EbsDeviceVolumeType.GP3
            ),
            removal_policy=RemovalPolicy.RETAIN,
            enforce_https=True,
            node_to_node_encryption=True,
            encryption_at_rest=opensearch.EncryptionAtRestOptions(
                enabled=True
            ),
            logging=opensearch.LoggingOptions(
                slow_search_log_enabled=True,
                app_log_enabled=True,
                slow_index_log_enabled=True
            )
        )
        
        return domain
    
    def _create_ecs_cluster(self) -> ecs.Cluster:
        """Create ECS Fargate cluster"""
        cluster = ecs.Cluster(
            self,
            "CrawlerCluster",
            cluster_name=settings.ecs_cluster_name,
            vpc=self.vpc,
            container_insights=True
        )
        
        return cluster
    
    def _create_worker_service(self) -> ecs.FargateService:
        """Create ECS Fargate service for crawler workers"""
        # Task Definition
        task_definition = ecs.FargateTaskDefinition(
            self,
            "WorkerTaskDef",
            memory_limit_mib=2048,
            cpu=512
        )
        
        # Add container
        container = task_definition.add_container(
            "WorkerContainer",
            image=ecs.ContainerImage.from_registry("public.ecr.aws/docker/library/python:3.11-slim"),
            logging=ecs.LogDrivers.aws_logs(
                stream_prefix="crawler-worker",
                log_retention=logs.RetentionDays.ONE_MONTH
            ),
            environment={
                "REDIS_HOST": self.redis.attr_redis_endpoint_address,
                "AWS_REGION": self.region,
                "SQS_QUEUE_URL": self.main_queue.queue_url,
                "S3_BUCKET": self.bucket.bucket_name
            }
        )
        
        container.add_port_mappings(
            ecs.PortMapping(container_port=8080)
        )
        
        # Grant permissions
        self.main_queue.grant_consume_messages(task_definition.task_role)
        self.bucket.grant_write(task_definition.task_role)
        self.opensearch_domain.grant_write(task_definition.task_role)
        
        # Service
        service = ecs.FargateService(
            self,
            "WorkerService",
            cluster=self.cluster,
            task_definition=task_definition,
            desired_count=1,
            min_healthy_percent=50,
            max_healthy_percent=200,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            capacity_provider_strategies=[
                ecs.CapacityProviderStrategy(
                    capacity_provider="FARGATE_SPOT" if settings.get('infrastructure.use_spot_instances') else "FARGATE",
                    weight=1
                )
            ]
        )
        
        return service
    
    def _configure_autoscaling(self):
        """Configure auto-scaling based on SQS queue depth"""
        scaling = self.worker_service.auto_scale_task_count(
            min_capacity=1,
            max_capacity=settings.concurrency_limit
        )
        
        # Scale based on SQS queue depth
        scaling.scale_on_metric(
            "QueueDepthScaling",
            metric=self.main_queue.metric_approximate_number_of_messages_visible(),
            scaling_steps=[
                appscaling.ScalingInterval(upper=0, change=0),
                appscaling.ScalingInterval(lower=1, change=+1),
                appscaling.ScalingInterval(lower=10, change=+2),
                appscaling.ScalingInterval(lower=50, change=+5),
                appscaling.ScalingInterval(lower=100, change=+10)
            ],
            adjustment_type=appscaling.AdjustmentType.CHANGE_IN_CAPACITY
        )
    
    def _create_indexer_lambda(self) -> lambda_.Function:
        """Create Lambda function for S3 -> OpenSearch indexing"""
        # Lambda role
        lambda_role = iam.Role(
            self,
            "IndexerLambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaBasicExecutionRole"),
                iam.ManagedPolicy.from_aws_managed_policy_name("service-role/AWSLambdaVPCAccessExecutionRole")
            ]
        )
        
        # Grant permissions
        self.bucket.grant_read(lambda_role)
        self.opensearch_domain.grant_write(lambda_role)
        
        # Lambda function
        indexer_fn = lambda_.Function(
            self,
            "IndexerLambda",
            runtime=lambda_.Runtime.PYTHON_3_11,
            handler="indexer_lambda.lambda_handler",
            code=lambda_.Code.from_asset("lambda"),
            role=lambda_role,
            timeout=Duration.minutes(5),
            memory_size=512,
            vpc=self.vpc,
            vpc_subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS),
            environment={
                "OPENSEARCH_ENDPOINT": self.opensearch_domain.domain_endpoint,
                "INDEX_NAME": "crawlmaster-pages"
            }
        )
        
        # S3 trigger
        indexer_fn.add_event_source(
            lambda_event_sources.S3EventSource(
                self.bucket,
                events=[s3.EventType.OBJECT_CREATED],
                filters=[s3.NotificationKeyFilter(prefix="crawls/")]
            )
        )
        
        return indexer_fn
