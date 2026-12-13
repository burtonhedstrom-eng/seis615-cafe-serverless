# seis615-cafe-serverless

A serverless rebuild of the AWS **cafe-app** for SEIS 615. The original app
ran PHP on EC2 behind a load balancer with a MariaDB/RDS database. This
version keeps the same pages, look and nine products, but runs with no
servers to manage.

## Architecture

```
Customer (browser)
      |  HTTPS
      v
Amazon API Gateway (HTTP API, payload format 2.0)
      |  invokes
      v
AWS Lambda  (one Python 3.13 function: router + pages + data access)
      |  reads / writes
      v
Amazon DynamoDB  (ProductsTable, OrdersTable)
```

No EC2, VPC, load balancer, RDS, Secrets Manager or S3 website is involved.
A single Lambda function renders every page and serves the CSS and images;
DynamoDB holds the catalogue and the orders.

## How the original PHP/MariaDB pieces map to serverless

| Original cafe-app | Serverless version |
|---|---|
| Apache + PHP on EC2 | One AWS Lambda function (`CafeFunction`, Python 3.13, arm64) |
| Elastic Load Balancer / public IP | Amazon API Gateway HTTP API |
| `index.php` (home + About + Contact anchors) | `GET /`, plus dedicated `GET /about` and `GET /contact` routes |
| `menu.php` | `GET /menu` (order form) |
| `processOrder.php` | `POST /order` (validate, price server-side, store, confirm) |
| `orderHistory.php` | `GET /orderHistory` |
| `css/`, `images/` served by Apache | `GET /static/{proxy+}` served by Lambda (images base64-encoded) |
| `serverInfo.php` (EC2 instance metadata) | Server Information panel with Lambda facts |
| `getAppParameters.php` + Secrets Manager | Lambda environment variables (`CURRENCY`, `TIME_ZONE`, table names) |
| MariaDB `product` / `product_group` tables | `ProductsTable` + a static product group map in code |
| MariaDB `order` / `order_item` tables | `OrdersTable` (each order stores its items as a list) |
| `AUTO_INCREMENT` order numbers | Atomic counter item in `OrdersTable` (`UpdateItem ADD`) |

The Server Information panel now reports the Lambda **function name and
version, region, request ID, memory size, and whether the call was a cold
start** instead of EC2 IP/AZ/instance-id.

## Routes

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Home page |
| GET | `/about` | About Us |
| GET | `/contact` | Contact Us |
| GET | `/menu` | Menu with the order form |
| POST | `/order` | Place an order, then show the confirmation |
| GET | `/orderHistory` | All orders, newest first |
| GET | `/static/{proxy+}` | CSS and images (binary returned base64-encoded) |

Pages return `Content-Type: text/html; charset=utf-8`. Static CSS is served
as `text/css; charset=utf-8`; images are served with their image type and
base64-encoded so the HTTP API delivers the raw bytes.

## DynamoDB tables

**ProductsTable** — partition key `product_id` (Number). Attributes:
`product_name`, `description`, `price`, `product_group`, `image_url`.

**OrdersTable** — partition key `order_number` (Number). A real order stores
`order_date_time` (ISO, America/New_York), `amount`, and `items` (a list of
`product_id`, `product_name`, `price`, `quantity`, `amount`). A single
**counter item** at `order_number 0` holds a `next_value` attribute; each new
order does `UpdateItem ADD next_value :one` and uses the returned value as its
order number, so concurrent orders never collide. `orderHistory` skips the
counter item.

### Server-side pricing and validation

The Lambda recomputes every price and total from `ProductsTable`; it never
trusts prices sent by the browser. An order is rejected with **HTTP 400**
(and nothing is written) when it has no items, names an unknown product, or
has a quantity below 1 or above 99. Prices and amounts are `Decimal`.

## Template parameters

| Parameter | Default | Meaning |
|---|---|---|
| `Currency` | `$` | Currency symbol on prices and totals |
| `TimeZone` | `America/New_York` | Time zone used to timestamp orders |
| `LogRetentionDays` | `7` | CloudWatch log retention |
| `ThrottlingRateLimit` | `50` | HTTP API default-route steady request rate |
| `ThrottlingBurstLimit` | `100` | HTTP API default-route burst limit |

### Stack outputs

`CafeUrl`, `ApiId`, `FunctionName`, `ProductsTableName`, `OrdersTableName`.

## Running the tests

The tests run locally with no AWS account (DynamoDB is mocked with `moto`):

```bash
uv run --with pytest --with boto3 --with moto pytest -q
```

They check that every GET route returns 200 HTML, `/static` returns an image
as base64, a valid order is stored with the server-side total, a tampered
price still uses the table price, invalid orders return 400 and write
nothing, 20 parallel orders get 20 distinct order numbers, and
`orderHistory` lists orders newest first while skipping the counter item.

## Build, deploy, seed and delete

`sam build` needs a Python 3.13 interpreter on `PATH` (matching the Lambda
runtime). If you use `uv`, install one with `uv python install 3.13`.

```bash
# 1. Validate and build
sam validate --lint
sam build

# 2. Deploy the stack (settings come from samconfig.toml:
#    stack cafe-serverless, us-east-1, CAPABILITY_IAM, resolve_s3,
#    tags Project=cafe-sls)
sam deploy

# 3. Seed the nine products into the ProductsTable created by the stack
python scripts/seed_products.py --stack cafe-serverless --region us-east-1

# 4. Open the site
#    Use the CafeUrl value printed in the stack outputs.

# 5. Delete everything (tables, function, API, logs) when finished
sam delete --stack-name cafe-serverless --region us-east-1
```

The repository contains no account IDs, access keys or other secrets.
