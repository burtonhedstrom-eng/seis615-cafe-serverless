"""AWS Lambda handler and router for the serverless cafe.

Sits behind an HTTP API (payload format 2.0). Routes:

  GET  /                home page
  GET  /about           about us
  GET  /contact         contact us
  GET  /menu            menu with the order form
  POST /order           place an order, then show the confirmation
  GET  /orderHistory    all orders, newest first
  GET  /static/{proxy+} CSS and images (binary returned base64-encoded)

Order processing recomputes every price and amount from ProductsTable, so a
tampered price posted by the browser is ignored. Invalid orders (no items,
unknown product, quantity < 1 or > 99) return HTTP 400 and write nothing.
Order numbers come from an atomic counter in DynamoDB (see data.py).
"""

import base64
import os
import urllib.parse
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

from . import data, pages
from .products import PRODUCT_GROUPS

# --- Configuration from the environment (set by the SAM template) ---------
CURRENCY = os.environ.get("CURRENCY", "$")
TIME_ZONE = os.environ.get("TIME_ZONE", "America/New_York")

# Order validation limits.
MIN_QTY = 1
MAX_QTY = 99

# Directory holding the static assets bundled with the function.
STATIC_DIR = Path(__file__).resolve().parent / "static"

# Content types for the static route. Anything not listed is treated as
# binary and base64-encoded.
CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
}
# Types we return as UTF-8 text; everything else goes out base64-encoded.
TEXT_TYPES = {"text/css; charset=utf-8", "application/javascript; charset=utf-8"}

HTML_HEADERS = {"Content-Type": "text/html; charset=utf-8"}

# Module-level flag: True until the first invocation finishes, so the Server
# Information panel can report whether this was a cold start.
_COLD_START = True


# --- Response helpers -----------------------------------------------------

def _html_response(body, status=200):
    return {
        "statusCode": status,
        "headers": HTML_HEADERS,
        "body": body,
        "isBase64Encoded": False,
    }


def _server_context(event, context):
    """Assemble the facts shown in the Server Information panel."""
    global _COLD_START
    cold = _COLD_START
    _COLD_START = False
    request_id = getattr(context, "aws_request_id", "")
    return {
        "function_name": getattr(context, "function_name", os.environ.get("AWS_LAMBDA_FUNCTION_NAME", "")),
        "function_version": getattr(context, "function_version", os.environ.get("AWS_LAMBDA_FUNCTION_VERSION", "")),
        "region": os.environ.get("AWS_REGION", ""),
        "request_id": request_id,
        "memory_size": getattr(context, "memory_limit_in_mb", os.environ.get("AWS_LAMBDA_FUNCTION_MEMORY_SIZE", "")),
        "cold_start": cold,
    }


# --- Request parsing (HTTP API payload format 2.0) ------------------------

def _route_key(event):
    """Return (method, path) from an HTTP API v2 event."""
    rc = event.get("requestContext", {})
    http = rc.get("http", {})
    method = http.get("method", "GET")
    # rawPath is the full path; routeKey like "GET /menu" is also available.
    path = event.get("rawPath") or http.get("path") or "/"
    return method.upper(), path


def _decoded_body(event):
    """Return the request body as a string, decoding base64 if needed."""
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    return body


def _parse_order_form(event):
    """Parse the POST /order form body into {product_id: quantity}.

    The menu posts one productId per product plus a quantity_<id> field for
    each. We read the quantity_<id> fields, which carry the product id in the
    name, so the mapping is unambiguous. Returns a dict of int->int.
    """
    body = _decoded_body(event)
    # parse_qs keeps every repeated field; keep_blank_values so zeros count.
    parsed = urllib.parse.parse_qs(body, keep_blank_values=True)
    quantities = {}
    for key, values in parsed.items():
        if key.startswith("quantity_"):
            pid_str = key[len("quantity_"):]
            quantities[pid_str] = values[-1]  # last value wins
    return quantities


# --- Order processing -----------------------------------------------------

class OrderError(Exception):
    """Raised when an order fails validation; carries a user-facing message."""


def _build_order_items(quantities):
    """Validate the submitted quantities and build order items from the TABLE.

    quantities: {product_id_str: quantity_str}. Returns (items, total) where
    every price and amount is taken from ProductsTable, never from the form.
    Raises OrderError (-> HTTP 400) on any invalid input, writing nothing.
    """
    catalogue = data.get_products_by_id()
    items = []
    total = Decimal("0.00")

    for pid_str, qty_str in quantities.items():
        # Parse the quantity; ignore empty/zero lines (not ordered).
        try:
            qty = int(str(qty_str).strip() or "0")
        except (ValueError, TypeError):
            raise OrderError(f"Invalid quantity for product {pid_str}.")
        if qty == 0:
            continue
        if qty < MIN_QTY or qty > MAX_QTY:
            raise OrderError(
                f"Quantity for product {pid_str} must be between {MIN_QTY} and {MAX_QTY}."
            )

        # Parse the product id and look it up in the table.
        try:
            pid = int(pid_str)
        except (ValueError, TypeError):
            raise OrderError(f"Invalid product id {pid_str}.")
        product = catalogue.get(pid)
        if product is None:
            raise OrderError(f"Unknown product {pid_str}.")

        # Price comes from the table; amount computed server-side.
        price = Decimal(str(product["price"]))
        amount = (price * qty).quantize(Decimal("0.01"))
        total += amount
        items.append(
            {
                "product_id": pid,
                "product_name": product["product_name"],
                "price": price,
                "quantity": qty,
                "amount": amount,
            }
        )

    if not items:
        raise OrderError("Please select at least one item to buy.")

    return items, total.quantize(Decimal("0.01"))


def _place_order(quantities):
    """Validate, compute, allocate an order number and persist the order.

    Returns an order dict for the confirmation page. The order number is
    allocated AFTER validation so a rejected order does not burn a number.
    """
    items, total = _build_order_items(quantities)

    now = datetime.now(ZoneInfo(TIME_ZONE))
    order_date_time = now.strftime("%Y-%m-%d %H:%M:%S")

    order_number = data.next_order_number()
    data.put_order(order_number, order_date_time, total, items)

    return {
        "order_number": order_number,
        "date": order_date_time[0:10],
        "time": order_date_time[11:19],
        "amount": total,
        "items": items,
    }


# --- Static file serving --------------------------------------------------

def _serve_static(event, context):
    """Serve a file from static/ for GET /static/{proxy+}.

    Text types (CSS/JS) go out as UTF-8; everything else (images) is returned
    base64-encoded with isBase64Encoded=True so the HTTP API delivers the raw
    bytes. Path traversal outside static/ is refused.
    """
    _, path = _route_key(event)
    # Strip the leading /static/ to get the relative asset path.
    rel = path[len("/static/"):] if path.startswith("/static/") else ""
    rel = urllib.parse.unquote(rel)

    target = (STATIC_DIR / rel).resolve()
    # Refuse anything that escapes the static directory.
    if not str(target).startswith(str(STATIC_DIR)) or not target.is_file():
        return _html_response(
            pages.error_page(_server_context(event, context), "Not found."), status=404
        )

    content_type = CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream")
    raw = target.read_bytes()

    if content_type in TEXT_TYPES:
        return {
            "statusCode": 200,
            "headers": {"Content-Type": content_type},
            "body": raw.decode("utf-8"),
            "isBase64Encoded": False,
        }

    # Binary (images): base64-encode.
    return {
        "statusCode": 200,
        "headers": {"Content-Type": content_type},
        "body": base64.b64encode(raw).decode("ascii"),
        "isBase64Encoded": True,
    }


# --- Router / handler -----------------------------------------------------

def handler(event, context):
    """Lambda entry point: dispatch on (method, path)."""
    method, path = _route_key(event)
    ctx = None  # server-info context, built lazily per branch

    # Static assets first (prefix match).
    if method == "GET" and path.startswith("/static/"):
        return _serve_static(event, context)

    if method == "GET" and path == "/":
        return _html_response(pages.home_page(_server_context(event, context)))

    if method == "GET" and path == "/about":
        return _html_response(pages.about_page(_server_context(event, context)))

    if method == "GET" and path == "/contact":
        return _html_response(pages.contact_page(_server_context(event, context)))

    if method == "GET" and path == "/menu":
        ctx = _server_context(event, context)
        products = data.get_all_products()
        return _html_response(pages.menu_page(ctx, products, PRODUCT_GROUPS, CURRENCY))

    if method == "POST" and path == "/order":
        ctx = _server_context(event, context)
        quantities = _parse_order_form(event)
        try:
            order = _place_order(quantities)
        except OrderError as exc:
            # Invalid order: HTTP 400, nothing written.
            return _html_response(pages.error_page(ctx, str(exc)), status=400)
        return _html_response(pages.confirmation_page(ctx, order, CURRENCY))

    if method == "GET" and path == "/orderHistory":
        ctx = _server_context(event, context)
        orders = data.get_all_orders()
        return _html_response(pages.order_history_page(ctx, orders, CURRENCY))

    # Unknown route.
    return _html_response(
        pages.error_page(_server_context(event, context), "Page not found."),
        status=404,
    )
