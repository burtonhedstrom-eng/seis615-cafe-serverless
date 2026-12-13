"""Unit tests for the serverless cafe, run entirely against moto (no AWS).

Covered:
  - every GET route returns 200 and HTML
  - GET /static returns an image, base64-encoded
  - a valid order is stored with the server-side total
  - a tampered price in the form is ignored (table price wins)
  - invalid orders return 400 and write nothing
  - 20 orders placed in parallel threads get 20 distinct order numbers
  - orderHistory lists orders newest first and skips the counter item
"""

import base64
import threading
import urllib.parse
from decimal import Decimal

from cafe import app, data


# --- Event builders -------------------------------------------------------

def get_event(path):
    """Build an HTTP API v2 GET event for a path."""
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": "GET", "path": path}},
        "isBase64Encoded": False,
        "body": None,
    }


def post_order_event(form_fields):
    """Build an HTTP API v2 POST /order event from a dict of form fields.

    form_fields maps field name -> value; values are urlencoded into the body.
    """
    body = urllib.parse.urlencode(form_fields)
    return {
        "rawPath": "/order",
        "requestContext": {"http": {"method": "POST", "path": "/order"}},
        "isBase64Encoded": False,
        "body": body,
    }


# --- GET routes -----------------------------------------------------------

def test_get_routes_return_200_html(dynamodb, lambda_context):
    for path in ["/", "/about", "/contact", "/menu", "/orderHistory"]:
        resp = app.handler(get_event(path), lambda_context)
        assert resp["statusCode"] == 200, f"{path} -> {resp['statusCode']}"
        assert resp["headers"]["Content-Type"] == "text/html; charset=utf-8"
        assert resp["isBase64Encoded"] is False
        assert "<html>" in resp["body"]
        # Server Information panel with Lambda facts is present.
        assert "Server Information" in resp["body"]


def test_menu_lists_all_nine_products(dynamodb, lambda_context):
    resp = app.handler(get_event("/menu"), lambda_context)
    body = resp["body"]
    for name in ["Croissant", "Donut", "Coffee", "Latte", "Muffin"]:
        assert name in body
    # Nine quantity inputs, one per product.
    assert body.count('type="number"') == 9


# --- Static route ---------------------------------------------------------

def test_static_image_returns_base64(dynamodb, lambda_context):
    resp = app.handler(get_event("/static/images/Coffee.jpg"), lambda_context)
    assert resp["statusCode"] == 200
    assert resp["headers"]["Content-Type"] == "image/jpeg"
    assert resp["isBase64Encoded"] is True
    # Body decodes as a JPEG (starts with the JPEG SOI marker 0xFFD8).
    raw = base64.b64decode(resp["body"])
    assert raw[:2] == b"\xff\xd8"


def test_static_css_returns_text(dynamodb, lambda_context):
    resp = app.handler(get_event("/static/css/styles.css"), lambda_context)
    assert resp["statusCode"] == 200
    assert resp["headers"]["Content-Type"] == "text/css; charset=utf-8"
    assert resp["isBase64Encoded"] is False
    assert ".bodyStyle" in resp["body"]


def test_static_path_traversal_refused(dynamodb, lambda_context):
    resp = app.handler(get_event("/static/../app.py"), lambda_context)
    assert resp["statusCode"] == 404


# --- Valid order ----------------------------------------------------------

def test_valid_order_stored_with_server_total(dynamodb, lambda_context):
    # 2 Croissants ($1.50) + 1 Coffee ($3.00) = $6.00.
    event = post_order_event({"quantity_1": "2", "quantity_7": "1"})
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 200
    assert "Order Confirmation" in resp["body"]
    assert "$6.00" in resp["body"]

    # Exactly one real order was written, with the server-side total.
    orders = data.get_all_orders()
    assert len(orders) == 1
    assert orders[0]["amount"] == Decimal("6.00")
    assert orders[0]["order_number"] == 1
    # Items carry table prices and computed amounts.
    items = {it["product_id"]: it for it in orders[0]["items"]}
    assert items[1]["price"] == Decimal("1.50")
    assert items[1]["amount"] == Decimal("3.00")
    assert items[7]["amount"] == Decimal("3.00")


def test_tampered_price_uses_table_price(dynamodb, lambda_context):
    # Attacker posts a bogus price field for product 1; server must ignore it.
    event = post_order_event(
        {"quantity_1": "1", "price": "0.01", "price_1": "0.01"}
    )
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 200
    # Croissant is $1.50 in the table, not the $0.01 posted.
    assert "$1.50" in resp["body"]
    orders = data.get_all_orders()
    assert orders[0]["amount"] == Decimal("1.50")


# --- Invalid orders -> 400, nothing written -------------------------------

def test_empty_order_rejected(dynamodb, lambda_context):
    event = post_order_event({"quantity_1": "0", "quantity_7": "0"})
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 400
    assert data.get_all_orders() == []


def test_unknown_product_rejected(dynamodb, lambda_context):
    event = post_order_event({"quantity_999": "1"})
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 400
    assert data.get_all_orders() == []


def test_quantity_too_large_rejected(dynamodb, lambda_context):
    event = post_order_event({"quantity_1": "100"})
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 400
    assert data.get_all_orders() == []


def test_quantity_negative_rejected(dynamodb, lambda_context):
    event = post_order_event({"quantity_1": "-1"})
    resp = app.handler(event, lambda_context)
    assert resp["statusCode"] == 400
    assert data.get_all_orders() == []


# --- Concurrency: atomic order numbers ------------------------------------

def test_parallel_orders_get_distinct_numbers(dynamodb, lambda_context):
    def place():
        # One Donut per order; the atomic counter must hand out unique numbers.
        resp = app.handler(post_order_event({"quantity_2": "1"}), lambda_context)
        assert resp["statusCode"] == 200

    threads = [threading.Thread(target=place) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    orders = data.get_all_orders()
    assert len(orders) == 20
    order_numbers = [int(o["order_number"]) for o in orders]
    # 20 distinct numbers, none of them the counter item (0).
    assert len(set(order_numbers)) == 20
    assert 0 not in order_numbers
    assert sorted(order_numbers) == list(range(1, 21))


# --- Order history ordering & counter skipping ----------------------------

def test_order_history_newest_first_skips_counter(dynamodb, lambda_context):
    # Place three orders in sequence.
    for _ in range(3):
        app.handler(post_order_event({"quantity_2": "1"}), lambda_context)

    resp = app.handler(get_event("/orderHistory"), lambda_context)
    assert resp["statusCode"] == 200
    body = resp["body"]

    # The counter item (order_number 0) never appears.
    assert "Order Number: 0" not in body

    # Orders appear newest first: 3 before 2 before 1 in the page text.
    pos3 = body.find("Order Number: 3")
    pos2 = body.find("Order Number: 2")
    pos1 = body.find("Order Number: 1")
    assert pos3 != -1 and pos2 != -1 and pos1 != -1
    assert pos3 < pos2 < pos1

    # get_all_orders also skips the counter and returns newest first.
    orders = data.get_all_orders()
    assert [int(o["order_number"]) for o in orders] == [3, 2, 1]
