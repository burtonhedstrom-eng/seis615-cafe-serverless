# seis615-cafe-serverless

SEIS 615 serverless assignment: a serverless version of the cafe-app built on Amazon API Gateway, AWS Lambda and Amazon DynamoDB. A customer's browser calls an HTTP API, which invokes a single Python Lambda function that renders the cafe pages and reads and writes order data in DynamoDB, with no EC2, VPC, load balancer or RDS. This repository holds the AWS SAM template, Lambda source, product seeder, and unit tests; it is a placeholder skeleton at this stage.
