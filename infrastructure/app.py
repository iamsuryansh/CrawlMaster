#!/usr/bin/env python3
import aws_cdk as cdk
from stacks.crawler_stack import CrawlerStack
from app.config import settings

app = cdk.App()

CrawlerStack(
    app,
    "CrawlMasterStack",
    env=cdk.Environment(
        account=app.node.try_get_context("account"),
        region=settings.aws_region
    ),
    description="CrawlMaster: Distributed web crawling infrastructure"
)

app.synth()
