"""HTML rendering for the serverless cafe.

Each function returns a full HTML document that keeps the look of the
original cafe-app: the same "Cafe" header, the orange navigation bar, the
same colors, images, copy and page structure. The only visible change is the
Server Information panel, which now reports Lambda facts instead of EC2
instance metadata.

Styling comes from /static/css/styles.css (and menu.css on the menu page);
images are served from /static/images/... by the same Lambda. Money is
formatted with the currency symbol from the CURRENCY env var and two
decimals.
"""

import html
from decimal import Decimal


def money(currency, value):
    """Format a Decimal/number as e.g. $1.50."""
    return "{}{:.2f}".format(currency, Decimal(value))


def _page_head(title, extra_css=""):
    """Shared <head> + header banner used by every page."""
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <link rel="stylesheet" href="/static/css/styles.css">
    {extra_css}
</head>
<body class="bodyStyle">
    <div id="header" class="mainHeader">
        <hr>
        <div class="center">Caf&eacute;</div>
    </div>
    <br>
"""


def server_info_panel(ctx):
    """Render the Server Information panel with Lambda facts.

    ctx is a dict assembled by app.py from the Lambda context and environment:
    function_name, function_version, region, request_id, memory_size,
    cold_start (bool).
    """
    cold = "Yes" if ctx.get("cold_start") else "No"
    return f"""    <hr>
    <div class="center">
        <h3>Server Information</h3>
        <p>
            Function: {html.escape(str(ctx.get('function_name', '')))}
            &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Version: {html.escape(str(ctx.get('function_version', '')))}
            &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Region: {html.escape(str(ctx.get('region', '')))}
        </p>
        <p>
            Request ID: {html.escape(str(ctx.get('request_id', '')))}
            &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Memory: {html.escape(str(ctx.get('memory_size', '')))} MB
            &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Cold start: {cold}
        </p>
    </div>
"""


COPYRIGHT = """    <div id="Copyright" class="center">
        <h5>&copy; 2020, Amazon Web Services, Inc. or its Affiliates. All rights reserved.</h5>
    </div>
"""


def _nav(active=None):
    """Top navigation bar. `active` marks the current page link."""
    def link(href, label, key):
        cls = ' class="active"' if active == key else ""
        return f'        <a href="{href}"{cls}>{label}</a>'

    return (
        '    <hr>\n'
        '    <div class="topnav">\n'
        + link("/", "Home", "home") + "\n"
        + link("/about", "About Us", "about") + "\n"
        + link("/contact", "Contact Us", "contact") + "\n"
        + link("/menu", "Menu", "menu") + "\n"
        + link("/orderHistory", "Order History", "orderHistory") + "\n"
        + "    </div>\n    <hr>\n"
    )


def home_page(ctx):
    """Home page: the main pictures, blurb and product-teaser tables."""
    out = _page_head("Caf&eacute;!")
    out += server_info_panel(ctx)
    out += _nav(active="home")
    out += """    <div id="mainContent">
        <div id="mainPictures" class="center">
            <table>
                <tr>
                    <td><img src="/static/images/Coffee-and-Pastries.jpg" height=auto width="490"></td>
                    <td><img src="/static/images/Cake-Vitrine.jpg" height=auto width="450"></td>
                </tr>
            </table>
            <hr>
            <p>Our caf&eacute; offers an assortment of delicious and delectable pastries and coffees that will put a smile on your face. From cookies to croissants, tarts and cakes, each treat is especially prepared to excite your tastebuds and brighten your day!</p>
            <br>
            <table>
                <tr>
                    <td bgcolor="aquamarine">
                        <div class="cursiveText">Frank bakes a rich variety of cookies. Try them all!</div>
                        <table>
                            <tr>
                                <td><img src="/static/images/Cookies.jpg" height=auto width="300"></td>
                            </tr>
                        </table>
                    </td>
                    <td bgcolor="orange">
                        <table>
                            <tr>
                                <td><img src="/static/images/Cup-of-Hot-Chocolate.jpg" height=auto width="200"></td>
                                <td class="cursiveText">Tea,<br>Coffee,<br>Lattes,<br> and Hot Chocolate.<br>Yes, we have it!</td>
                            </tr>
                        </table>
                    </td>
                    <td bgcolor="aquamarine">
                        <div class="cursiveText">Our tarts are always <br/> a customer favorite!<br><br>
                        </div>
                        <table>
                            <tr>
                                <td><img src="/static/images/Strawberry-Tarts.jpg" height=auto width="170"></td>
                                <td><img src="/static/images/Strawberry-Blueberry-Tarts.jpg" height=auto width="170"></td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
            <hr>
        </div>
    </div>
"""
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def about_page(ctx):
    """About Us page (its own route in the serverless version)."""
    out = _page_head("Caf&eacute; About Us")
    out += server_info_panel(ctx)
    out += _nav(active="about")
    out += """    <div id="aboutUs" class="center">
        <div>
            <h2>About Us</h2>
        </div>
        <table>
            <tr>
                <td><img src="/static/images/Frank-Martha.jpg" height=auto width="400"></td>
                <td><p>Frank and Martha have been adding sweetness to their customers' lives since 2020.  Frank's recipes have been passed down from his mother and use simple and fresh ingredients to produce delightful flavors.  Both of them will personally greet you with a welcoming smile when you visit!</p></td>
            </tr>
        </table>
        <hr>
    </div>
"""
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def contact_page(ctx):
    """Contact Us page (its own route in the serverless version)."""
    out = _page_head("Caf&eacute; Contact Us")
    out += server_info_panel(ctx)
    out += _nav(active="contact")
    out += """    <div id="contactUs" align="center">
        <div>
            <h2>Contact Us</h2>
        </div>
        <table>
            <tr>
                <td><img src="/static/images/Coffee-Shop.jpg" height=auto width="120"></td>
            </tr>
        </table>
        <div><p>123 Any Street<br>Any Town, USA<br><br>Tel: +1-800-555-0193</p></div>
        <div>
            <h3>Hours</h3>
        </div>
        <div>Weekdays: 6:00am - 6:00pm<br>Saturday: 7:00am - 7:00pm<br>Closed on Sundays</div>
        <hr>
    </div>
"""
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def menu_page(ctx, products, groups, currency):
    """Menu page with the order form.

    Products are grouped by product_group, each shown as a card with a
    quantity input. The hidden productId/quantity fields are posted to
    /order; the server recomputes all prices from the table, so the price
    fields are display-only and never trusted.
    """
    extra_css = '<link rel="stylesheet" href="/static/css/menu.css">'
    out = _page_head("Caf&eacute; Menu", extra_css)
    out += server_info_panel(ctx)
    out += _nav(active="menu")

    if not products:
        out += '    <br><p class="center">There are no items on the menu.</p>\n'
        out += COPYRIGHT + "</body>\n</html>\n"
        return out

    out += '    <form id="orderForm" action="/order" method="post" onsubmit="return validateOrder()">\n'

    previous_group = None
    for p in products:
        group = int(p["product_group"])
        if group != previous_group:
            group_name = html.escape(groups.get(group, ""))
            out += "    <hr>\n"
            out += '    <div class="cursiveText">\n'
            out += f"        <p>{group_name}</p>\n"
            out += "    </div>\n"
            previous_group = group

        price = money(currency, p["price"])
        name = html.escape(p["product_name"])
        desc = html.escape(p["description"])
        pid = int(p["product_id"])
        img = html.escape(p["image_url"])
        out += f"""    <div class="column">
        <div class="card">
            <img src="{img}" style="width: 100%">
            <div class="container">
                <h2 class="productTitle">{name}</h2>
                <p class="center">{price}</p>
                <p class="center">{desc}</p>
                <input type="hidden" name="productId" value="{pid}">
                <div class="center">
                    Quantity: <input name="quantity_{pid}" type="number" min="0" max="99" value="0" maxlength="2">
                </div>
                <br>
            </div>
        </div>
    </div>
"""

    out += """    <div>
        <p class="center">Review your quantities, then submit. The caf&eacute; calculates the total.</p>
    </div>
    <br> <input type="Submit" value="Submit Order" class="button">
    <br> <br> <input type="Reset" value="Reset Order" class="button">
    </form>
    <script>
        /* Client-side guard only: the server recomputes every price and total
           and rejects an order with no items (HTTP 400). */
        function validateOrder() {
            var inputs = document.querySelectorAll('input[type=number]');
            var total = 0;
            for (var i = 0; i < inputs.length; i++) {
                total += parseInt(inputs[i].value || '0', 10);
            }
            if (total <= 0) {
                alert('Please select at least one item to buy.');
                return false;
            }
            return true;
        }
    </script>
"""
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def _order_items_table(items, currency):
    """Render the shared order-items table used by confirmation and history."""
    out = '    <table style="width: 80%">\n'
    out += "        <tr><th>Item</th><th>Price</th><th>Quantity</th><th>Amount</th></tr>\n"
    for it in items:
        out += "        <tr>\n"
        out += f'            <td align="center">{html.escape(it["product_name"])}</td>\n'
        out += f'            <td align="center">{money(currency, it["price"])}</td>\n'
        out += f'            <td align="center">{int(it["quantity"])}</td>\n'
        out += f'            <td align="center">{money(currency, it["amount"])}</td>\n'
        out += "        </tr>\n"
    out += "    </table>\n"
    return out


def confirmation_page(ctx, order, currency):
    """Order confirmation page shown after a successful POST /order.

    order is a dict: order_number, date, time, amount, items.
    """
    out = _page_head("Caf&eacute; Order Confirmation")
    out += server_info_panel(ctx)
    out += _nav()
    out += '    <div class="cursiveText">\n        <p>Order Confirmation</p>\n    </div>\n'
    out += '    <p class="center">Thank for your order! It will be available for pickup within 15 minutes. Your order number and details are shown below.</p>\n'
    out += "    <div>\n        <p>\n"
    out += (
        f'            <b>Order Number: {int(order["order_number"])}'
        f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Date: {html.escape(order["date"])}'
        f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Time: {html.escape(order["time"])}'
        f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Amount: {money(currency, order["amount"])}</b>\n'
    )
    out += "        </p>\n"
    out += _order_items_table(order["items"], currency)
    out += "    </div>\n    <hr>\n"
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def order_history_page(ctx, orders, currency):
    """Order History page: all orders, newest first, each with its items.

    orders is the list from data.get_all_orders() (counter item already
    skipped). order_date_time is an ISO string "YYYY-MM-DD HH:MM:SS".
    """
    out = _page_head("Caf&eacute; Order History")
    out += server_info_panel(ctx)
    out += _nav(active="orderHistory")
    out += '    <div class="cursiveText">\n        <p>Order History</p>\n    </div>\n'

    if not orders:
        out += '    <p class="center">You have no orders at this time.</p>\n'
        out += "    <hr>\n" + COPYRIGHT + "</body>\n</html>\n"
        return out

    for order in orders:
        dt = str(order.get("order_date_time", ""))
        date_part = dt[0:10]
        time_part = dt[11:19]
        out += "    <div>\n        <p>\n"
        out += (
            f'            <b>Order Number: {int(order["order_number"])}'
            f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Date: {html.escape(date_part)}'
            f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Time: {html.escape(time_part)}'
            f'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Amount: {money(currency, order["amount"])}</b>\n'
        )
        out += "        </p>\n"
        out += _order_items_table(order.get("items", []), currency)
        out += "    </div>\n    <hr>\n"

    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out


def error_page(ctx, message):
    """Simple 400 page for invalid orders, keeping the cafe chrome."""
    out = _page_head("Caf&eacute; Order Error")
    out += server_info_panel(ctx)
    out += _nav()
    out += '    <div class="cursiveText">\n        <p>Order Error</p>\n    </div>\n'
    out += f'    <p class="center">{html.escape(message)}</p>\n'
    out += COPYRIGHT
    out += "</body>\n</html>\n"
    return out
