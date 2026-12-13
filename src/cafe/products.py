"""Canonical product catalogue for the serverless cafe.

These nine products come straight from the original cafe-app database
seed (db/sql/create-db.sql). They are the single source of truth used by
scripts/seed_products.py to load the DynamoDB ProductsTable, and the tests
compare against this list.

Prices are stored as Decimal so they round-trip into DynamoDB (which has no
float type) without binary floating-point error. product_group 1 is
"Pastries" and 2 is "Drinks" (from the original product_group table).
image_url points at the /static route served by the same Lambda.
"""

from decimal import Decimal

# Product group numbers -> display names (original product_group table).
PRODUCT_GROUPS = {
    1: "Pastries",
    2: "Drinks",
}

# The nine products. order matters only for display; the menu is sorted by
# (product_group, product_id) to match the original ORDER BY.
PRODUCTS = [
    {
        "product_id": 1,
        "product_name": "Croissant",
        "description": "Fresh, buttery and fluffy... Simply delicious!",
        "price": Decimal("1.50"),
        "product_group": 1,
        "image_url": "/static/images/Croissants.jpg",
    },
    {
        "product_id": 2,
        "product_name": "Donut",
        "description": "We have more than half-a-dozen flavors!",
        "price": Decimal("1.00"),
        "product_group": 1,
        "image_url": "/static/images/Donuts.jpg",
    },
    {
        "product_id": 3,
        "product_name": "Chocolate Chip Cookie",
        "description": "Made with Swiss chocolate with a touch of Madagascar vanilla",
        "price": Decimal("2.50"),
        "product_group": 1,
        "image_url": "/static/images/Chocolate-Chip-Cookies.jpg",
    },
    {
        "product_id": 4,
        "product_name": "Muffin",
        "description": "Banana bread, blueberry, cranberry or apple",
        "price": Decimal("3.00"),
        "product_group": 1,
        "image_url": "/static/images/Muffins.jpg",
    },
    {
        "product_id": 5,
        "product_name": "Strawberry Blueberry Tart",
        "description": "Bursting with the taste and aroma of fresh fruit",
        "price": Decimal("3.50"),
        "product_group": 1,
        "image_url": "/static/images/Strawberry-Blueberry-Tarts.jpg",
    },
    {
        "product_id": 6,
        "product_name": "Strawberry Tart",
        "description": "Made with fresh ripe strawberries and a delicious whipped cream",
        "price": Decimal("3.50"),
        "product_group": 1,
        "image_url": "/static/images/Strawberry-Tarts.jpg",
    },
    {
        "product_id": 7,
        "product_name": "Coffee",
        "description": "Freshly-ground black or blended Columbian coffee",
        "price": Decimal("3.00"),
        "product_group": 2,
        "image_url": "/static/images/Coffee.jpg",
    },
    {
        "product_id": 8,
        "product_name": "Hot Chocolate",
        "description": "Rich and creamy, and made with real chocolate",
        "price": Decimal("3.00"),
        "product_group": 2,
        "image_url": "/static/images/Cup-of-Hot-Chocolate.jpg",
    },
    {
        "product_id": 9,
        "product_name": "Latte",
        "description": "Offered hot or cold and in various delicious flavors",
        "price": Decimal("3.50"),
        "product_group": 2,
        "image_url": "/static/images/Latte.jpg",
    },
]
