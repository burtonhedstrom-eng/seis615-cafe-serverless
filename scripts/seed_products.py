#!/usr/bin/env python3
"""Idempotent loader for the nine cafe products.

Writes every product from src/cafe/products.py into the DynamoDB
ProductsTable with put_item. Because each product has a fixed product_id,
put_item overwrites the same item every time, so running the script twice
leaves the table unchanged. Prints the product count at the end.

Usage:
    # explicit table name
    python scripts/seed_products.py --table my-products-table

    # or resolve the table name from the cafe-serverless stack output
    python scripts/seed_products.py --stack cafe-serverless --region us-east-1

Requires AWS credentials with write access to the table (DynamoDBCrudPolicy).
"""

import argparse
import sys
from pathlib import Path

import boto3

# Make the Lambda source importable whether run from the repo root or scripts/.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from cafe.products import PRODUCTS  # noqa: E402


def resolve_table_name(args):
    """Return the table name from --table, or the stack's ProductsTableName
    output when --stack is given."""
    if args.table:
        return args.table
    if args.stack:
        cfn = boto3.client("cloudformation", region_name=args.region)
        resp = cfn.describe_stacks(StackName=args.stack)
        outputs = resp["Stacks"][0].get("Outputs", [])
        for out in outputs:
            if out["OutputKey"] == "ProductsTableName":
                return out["OutputValue"]
        raise SystemExit(
            f"Stack {args.stack} has no ProductsTableName output."
        )
    raise SystemExit("Provide --table NAME or --stack STACK_NAME.")


def seed(table_name, region):
    """Put every product into the named table; return the product count."""
    dynamodb = boto3.resource("dynamodb", region_name=region)
    table = dynamodb.Table(table_name)

    for product in PRODUCTS:
        # put_item replaces the item with the same product_id, so re-running
        # the seeder is a no-op (idempotent).
        table.put_item(Item=dict(product))

    return len(PRODUCTS)


def main():
    parser = argparse.ArgumentParser(description="Seed the cafe ProductsTable.")
    parser.add_argument("--table", help="ProductsTable name to load.")
    parser.add_argument("--stack", help="CloudFormation stack to read ProductsTableName from.")
    parser.add_argument("--region", default="us-east-1", help="AWS region (default us-east-1).")
    args = parser.parse_args()

    table_name = resolve_table_name(args)
    count = seed(table_name, args.region)
    print(f"Seeded {count} products into {table_name}.")


if __name__ == "__main__":
    main()
