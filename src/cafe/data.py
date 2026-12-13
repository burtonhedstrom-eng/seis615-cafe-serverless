"""DynamoDB data access for the serverless cafe.

Two tables (names come from environment variables set by the SAM template):

  ProductsTable  partition key product_id (Number)
  OrdersTable    partition key order_number (Number)

The OrdersTable also holds a single "counter" item at order_number 0. Every
new order does an atomic UpdateItem with `ADD order_number :one` on that item
and uses the returned value as the next order number. Because DynamoDB
serialises the ADD, two orders placed at the same instant can never receive
the same number. orderHistory ignores item 0.

Prices and amounts are stored as Decimal; boto3 maps DynamoDB Number to
Decimal, so no float ever touches the money path.
"""

import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Attr

# Reuse one resource/table handle across warm invocations (module scope runs
# once per cold start). Table names default to the local test names but are
# overridden by the Lambda environment in production.
_dynamodb = None
_products_table = None
_orders_table = None

# order_number of the atomic counter item; real orders start at 1.
COUNTER_ID = 0


def _resource():
    """Lazily create (and cache) the DynamoDB resource."""
    global _dynamodb
    if _dynamodb is None:
        _dynamodb = boto3.resource("dynamodb")
    return _dynamodb


def products_table():
    """Return the cached ProductsTable handle."""
    global _products_table
    if _products_table is None:
        name = os.environ.get("PRODUCTS_TABLE", "ProductsTable")
        _products_table = _resource().Table(name)
    return _products_table


def orders_table():
    """Return the cached OrdersTable handle."""
    global _orders_table
    if _orders_table is None:
        name = os.environ.get("ORDERS_TABLE", "OrdersTable")
        _orders_table = _resource().Table(name)
    return _orders_table


def reset_cache():
    """Drop cached handles. Tests call this after re-pointing the region/env
    so a fresh moto-backed resource is picked up."""
    global _dynamodb, _products_table, _orders_table
    _dynamodb = None
    _products_table = None
    _orders_table = None


def get_all_products():
    """Return every product, sorted by (product_group, product_id) to match
    the original menu ordering. Scan is fine: the catalogue is tiny (9 rows)."""
    items = products_table().scan().get("Items", [])
    items.sort(key=lambda p: (int(p["product_group"]), int(p["product_id"])))
    return items


def get_product(product_id):
    """Return one product by id, or None if it does not exist."""
    resp = products_table().get_item(Key={"product_id": int(product_id)})
    return resp.get("Item")


def get_products_by_id():
    """Return a dict {product_id: product} for server-side price lookups."""
    return {int(p["product_id"]): p for p in get_all_products()}


def next_order_number():
    """Atomically increment the counter item and return the new order number.

    The counter lives in a dedicated item at order_number 0. DynamoDB will not
    let you ADD to a key attribute, so the running count is held in a separate
    attribute `next_value`. `ADD next_value :one` creates it at :one on first
    use (a missing number attribute is treated as 0), so the first real order
    is 1. DynamoDB serialises the update per item, so two concurrent orders can
    never get the same number. ReturnValues=UPDATED_NEW returns the value after
    the add.
    """
    resp = orders_table().update_item(
        Key={"order_number": COUNTER_ID},
        UpdateExpression="ADD next_value :one",
        ExpressionAttributeValues={":one": 1},
        ReturnValues="UPDATED_NEW",
    )
    return int(resp["Attributes"]["next_value"])


def put_order(order_number, order_date_time, amount, items):
    """Write one order item to OrdersTable.

    items is a list of dicts: product_id, product_name, price, quantity,
    amount (all already computed server-side)."""
    orders_table().put_item(
        Item={
            "order_number": int(order_number),
            "order_date_time": order_date_time,
            "amount": amount,
            "items": items,
        }
    )


def get_all_orders():
    """Return all real orders (skipping the counter item 0), newest first."""
    resp = orders_table().scan(
        FilterExpression=Attr("order_number").gt(COUNTER_ID)
    )
    items = resp.get("Items", [])
    items.sort(key=lambda o: int(o["order_number"]), reverse=True)
    return items
