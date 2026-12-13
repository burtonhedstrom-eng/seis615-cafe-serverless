"""Shared pytest fixtures: a moto-backed DynamoDB with the two cafe tables.

Everything here runs locally with no AWS account. We set fake credentials and
a region before importing boto3-using code, start moto's DynamoDB mock, create
ProductsTable and OrdersTable, seed the nine products and the order counter,
and hand the cafe app its environment (table names, currency, time zone).
"""

import os
import sys
from pathlib import Path

import pytest

# Make `cafe` importable from src/.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

# Fake AWS credentials + region so boto3/moto never touch real AWS.
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_SESSION_TOKEN", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ.setdefault("AWS_REGION", "us-east-1")

PRODUCTS_TABLE = "test-products"
ORDERS_TABLE = "test-orders"
os.environ["PRODUCTS_TABLE"] = PRODUCTS_TABLE
os.environ["ORDERS_TABLE"] = ORDERS_TABLE
os.environ["CURRENCY"] = "$"
os.environ["TIME_ZONE"] = "America/New_York"

import boto3  # noqa: E402
from moto import mock_aws  # noqa: E402

from cafe import data  # noqa: E402
from cafe.products import PRODUCTS  # noqa: E402


@pytest.fixture
def dynamodb():
    """Start moto, create and seed both tables, yield the resource."""
    with mock_aws():
        resource = boto3.resource("dynamodb", region_name="us-east-1")

        resource.create_table(
            TableName=PRODUCTS_TABLE,
            KeySchema=[{"AttributeName": "product_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "product_id", "AttributeType": "N"}],
            BillingMode="PAY_PER_REQUEST",
        )
        resource.create_table(
            TableName=ORDERS_TABLE,
            KeySchema=[{"AttributeName": "order_number", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "order_number", "AttributeType": "N"}],
            BillingMode="PAY_PER_REQUEST",
        )

        # Seed the nine products.
        products = resource.Table(PRODUCTS_TABLE)
        for product in PRODUCTS:
            products.put_item(Item=dict(product))

        # Seed the order counter item (order_number 0 holds the running count).
        resource.Table(ORDERS_TABLE).put_item(Item={"order_number": 0})

        # Drop any cached table handles so the app picks up the moto resource.
        data.reset_cache()

        yield resource

        data.reset_cache()


class FakeContext:
    """Minimal stand-in for the Lambda context object."""

    function_name = "CafeFunction"
    function_version = "$LATEST"
    memory_limit_in_mb = 256
    aws_request_id = "test-request-id"


@pytest.fixture
def lambda_context():
    return FakeContext()
