# Vizbot Portal API — AWS Lambda Deployment Guide

This is a complete guide to how the Vizbot Portal API backend is deployed and runs in production. It covers every layer — from the code changes needed to run on Lambda, to the AWS infrastructure, to how a request flows from the browser to the database and back.

Read this end-to-end before making any changes to the deployment.

---

## Table of Contents

1. [Concepts](#concepts)
2. [Architecture Overview](#architecture-overview)
3. [How a Request Flows (End-to-End)](#how-a-request-flows-end-to-end)
4. [Project Structure](#project-structure)
5. [How FastAPI Runs on Lambda (Mangum)](#how-fastapi-runs-on-lambda-mangum)
6. [Configuration and Secrets](#configuration-and-secrets)
7. [Authentication (Auth0 JWT)](#authentication-auth0-jwt)
8. [Database Connection](#database-connection)
9. [CORS (Cross-Origin Resource Sharing)](#cors-cross-origin-resource-sharing)
10. [The Deployment Package (Why It's Complicated)](#the-deployment-package-why-its-complicated)
11. [Cold Starts](#cold-starts)
12. [AWS Resources (What Was Created)](#aws-resources-what-was-created)
13. [Infrastructure Setup Commands (Step by Step)](#infrastructure-setup-commands-step-by-step)
14. [Deploying Code Changes](#deploying-code-changes)
15. [Local Development](#local-development)
16. [Troubleshooting](#troubleshooting)
17. [Useful Commands](#useful-commands)
18. [Cost Estimate](#cost-estimate)

---

## Concepts

If you're new to serverless, here's what each piece does:

### AWS Lambda
A service that runs your code without a server. You upload a zip file of your code, and AWS runs it whenever a request comes in. You don't manage any servers, OS, or runtime — AWS handles all of that. You pay only when your code is actually running (per-request + per-millisecond of compute time).

### API Gateway (HTTP API)
Lambda functions can't receive HTTP requests directly. API Gateway sits in front of Lambda and acts as the HTTP endpoint. When someone calls `https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/health`, API Gateway receives the request, translates it into a Lambda event, invokes the Lambda function, and returns the response to the caller.

We use **HTTP API** (v2), not REST API (v1). HTTP API is cheaper, faster, and simpler.

### Mangum
FastAPI is an ASGI web framework — it expects to receive HTTP requests via an ASGI server like Uvicorn. Lambda doesn't speak ASGI — it passes events (JSON dictionaries) to a handler function. **Mangum** is the bridge: it converts Lambda events into ASGI requests that FastAPI understands, and converts FastAPI's ASGI responses back into Lambda response format.

### Presigned URLs
S3 buckets are private. To let a browser upload or view a file, the backend generates a temporary URL that includes a cryptographic signature. This URL grants time-limited access (1 hour in our case) to a specific S3 object without exposing any credentials.

---

## Architecture Overview

```
Browser (field.vizbot.co / portal.vizbot.co)
  │
  │  HTTPS request
  ▼
API Gateway (HTTP API)
  │  ID: 873b80nvlg
  │  Region: eu-west-1
  │  Endpoint: https://873b80nvlg.execute-api.eu-west-1.amazonaws.com
  │
  │  1. Receives HTTP request
  │  2. Handles CORS preflight (OPTIONS) automatically
  │  3. Converts HTTP request to Lambda event (payload format v2.0)
  │  4. Invokes Lambda function
  │
  ▼
Lambda Function
  │  Name: vizbot-portal-api
  │  Runtime: Python 3.12
  │  Memory: 512 MB
  │  Timeout: 30 seconds
  │  Handler: app.main.handler
  │
  │  1. Mangum receives the Lambda event
  │  2. Mangum converts it to an ASGI request
  │  3. FastAPI processes the request (routing, auth, business logic)
  │  4. FastAPI returns an ASGI response
  │  5. Mangum converts it back to a Lambda response
  │
  ├──► AWS Secrets Manager (eu-west-1)
  │    Fetches DB credentials and Brevo API key at startup
  │
  ├──► Aurora PostgreSQL Serverless (eu-west-1)
  │    annotation-saas-dev-db-aurorainstance-2k5w7uvyrpks.ctvckmkytm8t.eu-west-1.rds.amazonaws.com:5432
  │    Publicly accessible (no VPC needed)
  │
  └──► S3: vizbot-raw-data-staging (eu-west-1)
       Generates presigned URLs for image upload/view
       (Browser uploads/downloads directly to/from S3, not through Lambda)
```

### Why eu-west-1?

The database (Aurora PostgreSQL) is in eu-west-1 (Ireland). The Lambda must be in the **same region** as the database to minimize latency. The frontend S3 buckets are in ap-south-1 (Mumbai), but that's fine — the frontend is served by CloudFront (global CDN), and API calls go to eu-west-1 regardless.

---

## How a Request Flows (End-to-End)

Here's what happens when a user opens the field app and loads their jobs:

### 1. Browser sends request
```
GET https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/api/v1/jobs
Authorization: Bearer eyJhbGciOiJSUzI1NiIs...  (Auth0 JWT token)
```

### 2. API Gateway receives it
- Checks CORS (is the origin `https://field.vizbot.co` allowed? Yes.)
- Converts the HTTP request into a Lambda event — a JSON dict like:
  ```json
  {
    "version": "2.0",
    "requestContext": { "http": { "method": "GET", "path": "/api/v1/jobs" } },
    "headers": { "authorization": "Bearer eyJ..." },
    "rawPath": "/api/v1/jobs"
  }
  ```

### 3. Lambda invokes `app.main.handler`
This is the `handler = Mangum(app, lifespan="off")` line in `app/main.py`. Mangum takes the event dict and creates a fake HTTP request that FastAPI can process.

### 4. FastAPI routes the request
- Matches `GET /api/v1/jobs` to the appropriate router endpoint
- Runs dependency injection: `get_current_user()` → validates the JWT token against Auth0's JWKS endpoint
- Runs `get_user_context()` → looks up the user in the database by their Auth0 ID, finds their org membership
- Executes the endpoint logic (e.g., queries the database for jobs assigned to this user)

### 5. Database query
- SQLAlchemy sends an async query via `asyncpg` to Aurora PostgreSQL
- Connection string was built at startup by fetching credentials from AWS Secrets Manager

### 6. Response returns
- FastAPI returns a JSON response
- Mangum converts it to Lambda's response format
- API Gateway converts it to an HTTP response with CORS headers
- Browser receives the JSON

---

## Project Structure

```
vizbot-portal-api/
├── app/
│   ├── __init__.py
│   ├── main.py              ← FastAPI app + Mangum handler
│   ├── config.py            ← Settings (env vars, Secrets Manager)
│   ├── db.py                ← SQLAlchemy engine + session
│   ├── auth.py              ← Auth0 JWT validation + UserContext
│   ├── annotations/         ← Annotation routes
│   ├── images/              ← Image upload/view (presigned URLs)
│   │   ├── router.py        ← POST /upload endpoint
│   │   ├── service.py       ← Presigned URL generation + resolve_submission_images
│   │   ├── models.py        ← Image SQLAlchemy model
│   │   └── schemas.py       ← Pydantic request/response schemas
│   ├── invitations/         ← Invitation routes
│   ├── projects/            ← Project + Job routes
│   │   ├── router.py        ← Project CRUD (portal app)
│   │   ├── jobs_router.py   ← Job CRUD (portal + field app)
│   │   ├── service.py       ← Business logic for projects and jobs
│   │   ├── models.py        ← Project + Job SQLAlchemy models
│   │   └── schemas.py       ← Pydantic schemas
│   ├── users/               ← User + Org routes
│   └── email/               ← Email sending (Brevo)
├── alembic/                 ← Database migrations
├── alembic.ini              ← Alembic config
├── requirements.txt         ← Python dependencies
├── deploy.sh                ← One-command deployment script
├── .env                     ← Local dev environment variables
├── .env.example             ← Template for .env
└── LAMBDA_DEPLOYMENT_SETUP.md  ← This file
```

---

## How FastAPI Runs on Lambda (Mangum)

### The Problem
FastAPI is designed to run on a persistent ASGI server (like Uvicorn). It expects long-lived processes, persistent connections, and lifespan events (startup/shutdown). Lambda is the opposite: each invocation is potentially a fresh process, and the function is frozen between invocations.

### The Solution
[Mangum](https://github.com/jordanerber/mangum) acts as an adapter. Two lines were added to `app/main.py`:

```python
from mangum import Mangum

# ... FastAPI app setup (routes, middleware, etc.) ...

handler = Mangum(app, lifespan="off")
```

- `handler` is the function Lambda calls. Lambda passes an event dict and context object.
- `lifespan="off"` disables ASGI lifespan events (startup/shutdown). These don't work well on Lambda because the process lifecycle is managed by AWS, not by us.
- Mangum reads the `version` field of the event to determine the API Gateway payload format (we use v2.0).

### What Mangum Does Per Request
1. Receives `(event, context)` from Lambda
2. Parses the event into HTTP method, path, headers, query params, body
3. Creates an ASGI scope (the internal representation of an HTTP request)
4. Calls FastAPI's ASGI app with this scope
5. Collects FastAPI's response (status code, headers, body)
6. Formats it as a Lambda response dict: `{"statusCode": 200, "headers": {...}, "body": "..."}`
7. Returns it to Lambda, which passes it to API Gateway, which returns it to the browser

### Handler Path
The Lambda handler is configured as `app.main.handler`. This means:
- Python module: `app.main` (the file `app/main.py`)
- Function name: `handler` (the `Mangum` instance)

### What `requirements.txt` Looks Like

```
fastapi>=0.115.0
uvicorn[standard]>=0.30.0    ← still needed for local dev, stripped from Lambda package
sqlalchemy[asyncio]>=2.0.0
asyncpg>=0.30.0
pydantic-settings>=2.0.0
alembic>=1.14.0
boto3>=1.35.0
PyJWT[crypto]>=2.9.0
httpx>=0.28.0
mangum>=0.19.0               ← the Lambda adapter
```

---

## Configuration and Secrets

### How Settings Work

`app/config.py` uses `pydantic-settings` to read configuration from environment variables:

```python
class Settings(BaseSettings):
    auth0_domain: str = ""
    auth0_audience: str = ""
    aws_region: str = "eu-west-1"
    aws_profile: str = ""       # Only used locally — empty string on Lambda
    db_secret_arn: str = ""
    s3_bucket: str = ""
    brevo_secret_arn: str = ""
    frontend_url: str = "http://localhost:5173"
    environment: str = "dev"
    debug: bool = False

    model_config = {"env_file": ".env"}  # Reads .env file locally, ignored on Lambda
```

- **Locally**: reads from `.env` file + any env vars you set
- **On Lambda**: reads from Lambda environment variables (configured via AWS CLI or console)

Settings are cached with `@lru_cache` so they're only loaded once per Lambda cold start.

### Database Credentials

The database password is **never stored in environment variables or code**. Instead:

1. The Lambda env var `DB_SECRET_ARN` points to an AWS Secrets Manager secret
2. At startup, `Settings.get_database_url()` calls Secrets Manager to fetch the secret
3. The secret contains: `{"username": "...", "password": "...", "host": "...", "port": 5432, "dbname": "..."}`
4. These are assembled into a SQLAlchemy connection string: `postgresql+asyncpg://user:pass@host:5432/dbname`

The Lambda's IAM role has `secretsmanager:GetSecretValue` permission on the specific secret ARNs.

### Lambda Environment Variables (Production)

| Variable | Value | Purpose |
|----------|-------|---------|
| `ENVIRONMENT` | `dev` | App environment identifier |
| `AUTH0_DOMAIN` | `annotate-vizbot-dev.uk.auth0.com` | Auth0 tenant for JWT validation |
| `AUTH0_AUDIENCE` | `https://api.annotate-vizbot.com` | Auth0 API audience for JWT validation |
| `DB_SECRET_ARN` | `arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-C3Cjx0` | Secrets Manager ARN for DB credentials |
| `BREVO_SECRET_ARN` | `arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-z9vOfE` | Secrets Manager ARN for Brevo email API key |
| `S3_BUCKET` | `vizbot-raw-data-staging` | S3 bucket for image uploads |
| `FRONTEND_URL` | `https://portal.vizbot.co` | Used in invitation email links |

Note: `AWS_PROFILE` is **not set** on Lambda. Locally you set it to `personal` so boto3 uses your IAM user credentials. On Lambda, boto3 automatically uses the Lambda execution role's temporary credentials (via STS).

### Local Development `.env`

```bash
ENVIRONMENT=dev
DEBUG=true
DB_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-C3Cjx0
AUTH0_DOMAIN=annotate-vizbot-dev.uk.auth0.com
AUTH0_AUDIENCE=https://api.annotate-vizbot.com
AWS_REGION=eu-west-1
AWS_PROFILE=personal       # ← This is the key difference from Lambda
BREVO_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-z9vOfE
FRONTEND_URL=http://localhost:5173
```

---

## Authentication (Auth0 JWT)

Every authenticated request carries a JWT token from Auth0. Here's how it's validated:

### Flow
1. Frontend calls `getAccessTokenSilently()` (Auth0 SDK) → gets a JWT
2. Frontend sends `Authorization: Bearer <token>` header
3. Backend's `get_current_user()` dependency validates the token:
   - Fetches Auth0's JWKS (JSON Web Key Set) from `https://{domain}/.well-known/jwks.json`
   - JWKS is cached in memory (`_jwks_cache`) for the lifetime of the Lambda instance
   - Finds the RSA public key matching the token's `kid` (key ID)
   - Verifies the token's signature, expiry, audience, and issuer
4. Returns the decoded JWT payload (contains `sub` — the Auth0 user ID)

### UserContext
For endpoints that need database user info (not just the JWT), `get_user_context()` goes further:
1. Takes the `sub` from the JWT payload
2. Looks up the user in the `users` table by `auth0_id`
3. Looks up their org membership in the `org_members` table
4. Returns a `UserContext(user_id, auth0_id, org_id, role)`

This is used by endpoints that need to know which organization the user belongs to.

---

## Database Connection

### Engine Setup (`app/db.py`)

```python
engine = create_async_engine(
    get_settings().get_database_url(),  # Fetches from Secrets Manager on first call
    echo=False,
    pool_pre_ping=True,    # Validates connections before using them
)
```

- Uses `asyncpg` as the PostgreSQL driver (async, non-blocking)
- `pool_pre_ping=True` is important on Lambda — connections can go stale between invocations when the Lambda is frozen. This setting tests each connection before using it and reconnects if needed.

### Lambda Connection Pooling Caveat

Lambda can run multiple instances concurrently. Each instance creates its own connection pool. Under high load, this can lead to many database connections. Aurora Serverless handles this well, but be aware of it.

The engine is created at module import time (when the Lambda cold starts). It persists across warm invocations of the same Lambda instance.

---

## CORS (Cross-Origin Resource Sharing)

CORS is configured in **two places**. This is intentional — they serve different purposes:

### 1. API Gateway CORS
Handles the **preflight OPTIONS request** automatically. When a browser sends a cross-origin request, it first sends an OPTIONS request to check if the server allows it. API Gateway handles this without invoking Lambda (saves cost and latency).

```
AllowOrigins: https://portal.vizbot.co, https://field.vizbot.co, http://localhost:5173, http://localhost:5174
AllowMethods: *
AllowHeaders: *
AllowCredentials: true
```

### 2. FastAPI CORSMiddleware
Adds CORS headers to **actual responses** (GET, POST, etc.). The FastAPI middleware currently allows all origins (`allow_origins=["*"]`). This is broader than API Gateway's config — in practice, API Gateway's stricter config takes precedence for preflight, and FastAPI's middleware adds headers to actual responses.

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### When you add a new frontend domain
You must add it to the **API Gateway CORS config**. Otherwise, the browser's preflight OPTIONS request will fail and the actual request will never be sent. Use this command:

```bash
aws apigatewayv2 update-api \
  --api-id 873b80nvlg \
  --cors-configuration 'AllowOrigins=https://portal.vizbot.co,https://field.vizbot.co,https://NEW-DOMAIN.vizbot.co,http://localhost:5173,http://localhost:5174,AllowMethods=*,AllowHeaders=*,AllowCredentials=true' \
  --region eu-west-1 \
  --profile personal
```

---

## The Deployment Package (Why It's Complicated)

### The Problem
Lambda runs on **Amazon Linux (x86_64)**. If you `pip install` on macOS, packages with compiled C extensions (like `pydantic_core`, `asyncpg`, `cryptography`) will contain macOS binaries that won't work on Linux.

We encountered this on the first deploy — the error was:
```
Runtime.ImportModuleError: Unable to import module 'app.main': No module named 'pydantic_core._pydantic_core'
```

### The Solution
Install dependencies with platform-specific flags:
```bash
pip install -r requirements.txt -t .build \
  --platform manylinux2014_x86_64 \  # Target Linux x86_64
  --only-binary=:all: \              # Only use pre-built wheels, never compile from source
  --python-version 3.12              # Match Lambda runtime version
```

- `--platform manylinux2014_x86_64` — download wheels built for Linux, not macOS
- `--only-binary=:all:` — refuse to compile anything from source (source compilation would produce macOS binaries)
- `--python-version 3.12` — match the Lambda runtime
- `-t .build` — install into a `.build/` directory (not your venv)

### Package Size Optimization
The deployment zip has a **50 MB limit** (uncompressed: 250 MB). To keep it under:

```bash
# Remove stuff Lambda doesn't need:
find .build -type d -name "__pycache__" -exec rm -rf {} +     # Bytecode cache
find .build -type d -name "*.dist-info" -exec rm -rf {} +     # Package metadata
find .build -type d -name "tests" -exec rm -rf {} +           # Test suites
rm -rf .build/uvicorn .build/websockets .build/watchfiles .build/httptools  # Dev server deps
```

Uvicorn is stripped because Lambda doesn't use it — Mangum replaces it. Current package size: ~36 MB.

### Package Structure
```
lambda.zip
├── app/                    ← Your application code
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── auth.py
│   ├── images/
│   ├── projects/
│   ├── users/
│   └── ...
├── fastapi/                ← Installed dependencies
├── mangum/
├── sqlalchemy/
├── asyncpg/
├── pydantic/
├── pydantic_core/          ← Compiled C extension (Linux x86_64)
├── boto3/
├── botocore/
├── jwt/
├── httpx/
└── ...
```

---

## Cold Starts

### What Is a Cold Start?
When Lambda hasn't been invoked for a while (~5-15 minutes), AWS shuts down the execution environment. The next request triggers a **cold start**: AWS provisions a new environment, downloads your code, loads the Python runtime, imports your modules, and then runs the handler. This adds latency to that first request.

### What Happens During Our Cold Start
1. Python runtime initializes
2. `app/main.py` is imported:
   - FastAPI app is created
   - All routers are registered
   - Mangum handler is created
3. `app/db.py` is imported:
   - `get_settings()` is called → reads env vars
   - `get_database_url()` is called → calls Secrets Manager API to fetch DB credentials
   - SQLAlchemy engine is created
4. First request is processed

Cold start time: **~2-4 seconds** (mostly Secrets Manager call + asyncpg connection). Subsequent warm requests: **~10-50ms**.

### How to Minimize Cold Start Impact
- **Keep the package small** — fewer files to load
- **Remove unused dependencies** — every import adds time
- **Don't worry too much** — for a dev/low-traffic app, cold starts are infrequent and acceptable

---

## AWS Resources (What Was Created)

### IAM Role: `vizbot-portal-api-lambda-role`

| Detail | Value |
|--------|-------|
| **Role ARN** | `arn:aws:iam::717703978334:role/vizbot-portal-api-lambda-role` |
| **Trusted Entity** | `lambda.amazonaws.com` (only Lambda can assume this role) |

**Attached Policies:**

1. **AWSLambdaBasicExecutionRole** (AWS managed)
   - Allows Lambda to write logs to CloudWatch Logs
   - Permissions: `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

2. **vizbot-portal-api-access** (inline policy)
   - `secretsmanager:GetSecretValue` on the DB credentials and Brevo API key secrets
   - `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject`, `s3:ListBucket` on `vizbot-raw-data-staging` bucket
   - These are scoped to specific resource ARNs — the role cannot access other secrets or buckets

### Lambda Function: `vizbot-portal-api`

| Detail | Value |
|--------|-------|
| **Region** | eu-west-1 (Ireland) |
| **Runtime** | Python 3.12 |
| **Handler** | `app.main.handler` |
| **Memory** | 512 MB |
| **Timeout** | 30 seconds |
| **Role** | `vizbot-portal-api-lambda-role` |
| **Package** | Zip file (~36 MB) |

### API Gateway: `vizbot-portal-api`

| Detail | Value |
|--------|-------|
| **API ID** | `873b80nvlg` |
| **Type** | HTTP API (v2) |
| **Endpoint** | `https://873b80nvlg.execute-api.eu-west-1.amazonaws.com` |
| **Stage** | `$default` (auto-deploy — changes take effect immediately) |
| **Route** | `$default` — catches ALL paths and methods, forwards to Lambda |
| **Integration** | `AWS_PROXY` to Lambda (payload format v2.0) |
| **Integration ID** | `1408fg1` |

**CORS Configuration:**
```
AllowOrigins:     https://portal.vizbot.co, https://field.vizbot.co, http://localhost:5173, http://localhost:5174
AllowMethods:     *
AllowHeaders:     *
AllowCredentials: true
```

**Lambda Permission:**
API Gateway needs explicit permission to invoke the Lambda function. This is a resource-based policy on the Lambda function itself (not the IAM role):
- Statement ID: `apigateway-invoke`
- Source ARN: `arn:aws:execute-api:eu-west-1:717703978334:873b80nvlg/*`

### Database: Aurora PostgreSQL Serverless

| Detail | Value |
|--------|-------|
| **Instance** | `annotation-saas-dev-db-aurorainstance-2k5w7uvyrpks` |
| **Endpoint** | `annotation-saas-dev-db-aurorainstance-2k5w7uvyrpks.ctvckmkytm8t.eu-west-1.rds.amazonaws.com` |
| **Port** | 5432 |
| **Region** | eu-west-1 |
| **Engine** | Aurora PostgreSQL (Serverless) |
| **Publicly Accessible** | Yes (this is why Lambda doesn't need VPC config) |
| **Credentials** | Stored in Secrets Manager: `dev/annotation-saas/db-credentials` |

### S3 Bucket: `vizbot-raw-data-staging`

| Detail | Value |
|--------|-------|
| **Region** | eu-west-1 |
| **Purpose** | Image storage for field app uploads |
| **CORS** | Allows PUT/GET from any origin (for presigned URL uploads from browser) |

---

## Infrastructure Setup Commands (Step by Step)

These are the exact commands that were run on 2026-03-16 to create the infrastructure from scratch. If you ever need to recreate it (e.g., in a new AWS account), follow these in order.

### Prerequisites
- AWS CLI installed and configured with `--profile personal`
- The Lambda deployment package (`lambda.zip`) already built (see [Deploying Code Changes](#deploying-code-changes))

### Step 1: Create the IAM Role

The Lambda function needs an IAM role that defines what AWS services it can access. First, create the role with a trust policy that allows Lambda to assume it:

```bash
aws iam create-role \
  --role-name vizbot-portal-api-lambda-role \
  --profile personal \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Effect": "Allow",
        "Principal": { "Service": "lambda.amazonaws.com" },
        "Action": "sts:AssumeRole"
      }
    ]
  }'
```

The `assume-role-policy-document` says: "Only the Lambda service is allowed to use this role."

### Step 2: Attach CloudWatch Logs Permission

Lambda needs to write logs to CloudWatch. This is an AWS-managed policy:

```bash
aws iam attach-role-policy \
  --role-name vizbot-portal-api-lambda-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole \
  --profile personal
```

### Step 3: Add Application-Specific Permissions

Our app needs to read secrets (for DB password and Brevo API key) and read/write S3 (for image uploads). We add these as an inline policy:

```bash
aws iam put-role-policy \
  --role-name vizbot-portal-api-lambda-role \
  --policy-name vizbot-portal-api-access \
  --profile personal \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Sid": "SecretsManagerAccess",
        "Effect": "Allow",
        "Action": "secretsmanager:GetSecretValue",
        "Resource": [
          "arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-*",
          "arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-*"
        ]
      },
      {
        "Sid": "S3Access",
        "Effect": "Allow",
        "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"],
        "Resource": [
          "arn:aws:s3:::vizbot-raw-data-staging",
          "arn:aws:s3:::vizbot-raw-data-staging/*"
        ]
      }
    ]
  }'
```

Note the wildcard `*` at the end of secret ARNs — Secrets Manager appends a random suffix to ARNs, so we match with a wildcard.

### Step 4: Create the Lambda Function

```bash
aws lambda create-function \
  --function-name vizbot-portal-api \
  --runtime python3.12 \
  --handler app.main.handler \
  --role "arn:aws:iam::717703978334:role/vizbot-portal-api-lambda-role" \
  --zip-file "fileb://lambda.zip" \
  --timeout 30 \
  --memory-size 512 \
  --region eu-west-1 \
  --profile personal \
  --environment 'Variables={ENVIRONMENT=dev,AUTH0_DOMAIN=annotate-vizbot-dev.uk.auth0.com,AUTH0_AUDIENCE=https://api.annotate-vizbot.com,DB_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-C3Cjx0,BREVO_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-z9vOfE,S3_BUCKET=vizbot-raw-data-staging,FRONTEND_URL=https://portal.vizbot.co}'
```

Key parameters:
- `--handler app.main.handler` — tells Lambda where to find the Mangum handler
- `--runtime python3.12` — must match the `--python-version` used during `pip install`
- `--timeout 30` — maximum execution time per request (seconds)
- `--memory-size 512` — CPU scales with memory on Lambda; 512MB is a good balance
- `--zip-file "fileb://lambda.zip"` — the `fileb://` prefix means "read from local file as binary"
- `--environment` — sets all env vars that `app/config.py` reads

### Step 5: Create API Gateway (HTTP API)

This creates the HTTP endpoint that the browser calls:

```bash
aws apigatewayv2 create-api \
  --name vizbot-portal-api \
  --protocol-type HTTP \
  --region eu-west-1 \
  --profile personal \
  --cors-configuration 'AllowOrigins=https://portal.vizbot.co,https://field.vizbot.co,http://localhost:5173,http://localhost:5174,AllowMethods=*,AllowHeaders=*,AllowCredentials=true'
```

Result: API ID `873b80nvlg`, endpoint `https://873b80nvlg.execute-api.eu-west-1.amazonaws.com`

### Step 6: Create Lambda Integration

Tell API Gateway that requests should be forwarded to our Lambda function:

```bash
aws apigatewayv2 create-integration \
  --api-id 873b80nvlg \
  --integration-type AWS_PROXY \
  --integration-uri "arn:aws:lambda:eu-west-1:717703978334:function:vizbot-portal-api" \
  --payload-format-version 2.0 \
  --region eu-west-1 \
  --profile personal
```

- `AWS_PROXY` means API Gateway passes the entire request to Lambda (method, headers, body, path) and returns Lambda's response directly
- `payload-format-version 2.0` is the newer, simpler event format (Mangum supports both 1.0 and 2.0)

Result: Integration ID `1408fg1`

### Step 7: Create a Catch-All Route

Route ALL requests (any path, any method) to the Lambda integration:

```bash
aws apigatewayv2 create-route \
  --api-id 873b80nvlg \
  --route-key '$default' \
  --target "integrations/1408fg1" \
  --region eu-west-1 \
  --profile personal
```

`$default` is a special route key that matches everything. FastAPI handles the actual path routing internally.

### Step 8: Create Auto-Deploy Stage

A "stage" is like a deployment environment. `$default` with auto-deploy means changes take effect immediately:

```bash
aws apigatewayv2 create-stage \
  --api-id 873b80nvlg \
  --stage-name '$default' \
  --auto-deploy \
  --region eu-west-1 \
  --profile personal
```

### Step 9: Grant API Gateway Permission to Invoke Lambda

Lambda has a resource-based policy that controls who can invoke it. We need to allow API Gateway:

```bash
aws lambda add-permission \
  --function-name vizbot-portal-api \
  --statement-id apigateway-invoke \
  --action lambda:InvokeFunction \
  --principal apigateway.amazonaws.com \
  --source-arn "arn:aws:execute-api:eu-west-1:717703978334:873b80nvlg/*" \
  --region eu-west-1 \
  --profile personal
```

Without this, API Gateway would get a 500 error when trying to invoke the Lambda. The `/*` wildcard allows any route/method on this specific API Gateway.

### Step 10: Verify

```bash
curl https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/health
# Should return: {"status":"ok"}
```

---

## Deploying Code Changes

### Quick Deploy (Recommended)

```bash
./deploy.sh
```

### What `deploy.sh` Does (Line by Line)

```bash
#!/bin/bash
set -euo pipefail                    # Exit on error, undefined vars, pipe failures

FUNCTION_NAME="vizbot-portal-api"
REGION="eu-west-1"
AWS_PROFILE="personal"
ROLE_ARN="arn:aws:iam::717703978334:role/vizbot-portal-api-lambda-role"

cd "$(dirname "$0")"                 # Ensure we're in the repo root

# 1. Clean previous build artifacts
rm -rf .build lambda.zip

# 2. Install Python dependencies for Linux x86_64
#    - -t .build: install into .build/ directory (not your venv)
#    - --platform: target Lambda's OS (Amazon Linux)
#    - --only-binary: don't compile from source (would produce macOS binaries)
#    - --python-version: match Lambda runtime
pip install -r requirements.txt -t .build --quiet --upgrade \
  --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12

# 3. Copy your application code into the build directory
cp -r app .build/app

# 4. Remove unnecessary files to reduce package size
find .build -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find .build -type d -name "*.dist-info" -exec rm -rf {} + 2>/dev/null || true
find .build -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true
rm -rf .build/uvicorn .build/websockets .build/watchfiles .build/httptools 2>/dev/null || true

# 5. Create the zip package
cd .build
zip -r ../lambda.zip . -q             # -q = quiet (no file listing)
cd ..

# 6. Check if the function already exists
if aws lambda get-function --function-name "$FUNCTION_NAME" ... > /dev/null 2>&1; then
  # Update existing function code
  aws lambda update-function-code \
    --function-name "$FUNCTION_NAME" \
    --zip-file "fileb://lambda.zip" \
    ...
else
  # Create new function (first deploy only)
  aws lambda create-function \
    --function-name "$FUNCTION_NAME" \
    --runtime python3.12 \
    --handler app.main.handler \
    ...
fi

# 7. Clean up build artifacts
rm -rf .build lambda.zip
```

### Manual Deploy

If you need to deploy step by step (e.g., for debugging):

```bash
# Step 1: Install deps for Lambda
pip install -r requirements.txt -t .build --upgrade \
  --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12

# Step 2: Copy app code
cp -r app .build/app

# Step 3: Clean unnecessary files
find .build -type d -name "__pycache__" -exec rm -rf {} +
find .build -type d -name "*.dist-info" -exec rm -rf {} +
rm -rf .build/uvicorn .build/websockets .build/watchfiles .build/httptools

# Step 4: Create zip
cd .build && zip -r ../lambda.zip . -q && cd ..

# Step 5: Deploy
aws lambda update-function-code \
  --function-name vizbot-portal-api \
  --zip-file "fileb://lambda.zip" \
  --region eu-west-1 \
  --profile personal

# Step 6: Clean up
rm -rf .build lambda.zip
```

### Updating Environment Variables

Environment variable changes **don't require a code deploy**:

```bash
aws lambda update-function-configuration \
  --function-name vizbot-portal-api \
  --region eu-west-1 \
  --profile personal \
  --environment 'Variables={ENVIRONMENT=dev,AUTH0_DOMAIN=annotate-vizbot-dev.uk.auth0.com,AUTH0_AUDIENCE=https://api.annotate-vizbot.com,DB_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-C3Cjx0,BREVO_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-z9vOfE,S3_BUCKET=vizbot-raw-data-staging,FRONTEND_URL=https://portal.vizbot.co}'
```

**WARNING**: The `--environment` parameter **replaces ALL env vars**. You must include every variable, not just the one you're changing. If you omit a variable, it will be deleted.

---

## Local Development

To run the API locally (without Lambda), use Uvicorn:

```bash
# Activate your virtual environment
source venv/bin/activate

# Install dependencies (macOS versions, not Linux)
pip install -r requirements.txt

# Run the server
uvicorn app.main:app --reload --port 8000
```

This uses the `.env` file which has `AWS_PROFILE=personal` (so boto3 uses your local IAM credentials) and `FRONTEND_URL=http://localhost:5173`.

The `handler = Mangum(app, lifespan="off")` line in `main.py` is harmless when running locally — it creates the Mangum handler but Uvicorn doesn't use it.

---

## Troubleshooting

### "No module named 'pydantic_core._pydantic_core'"
You installed dependencies for macOS instead of Linux. Rebuild with `--platform manylinux2014_x86_64 --only-binary=:all:`.

### CORS errors in browser console
Check two things:
1. Is the origin in API Gateway's CORS config? (see [CORS section](#cors-cross-origin-resource-sharing))
2. Is the Lambda returning an error? CORS errors can mask underlying 500 errors — check Lambda logs.

### "Project not found" on image upload
The image upload endpoint checks project access. Field workers don't belong to the org that owns the project — they're authorized via job assignment. Make sure the endpoint uses `get_user_context()` (not `get_current_user()`) and passes both `org_id` and `user_id` to `get_project()`.

### Presigned URL returns 403 from S3
1. Check the S3 bucket region matches `aws_region` in settings
2. Make sure the S3 client uses SigV4: `config=Config(signature_version="s3v4")`
3. Check the Lambda role has `s3:PutObject` / `s3:GetObject` on the bucket

### Lambda returns 500 but no details
Check CloudWatch Logs:
```bash
aws logs tail /aws/lambda/vizbot-portal-api \
  --region eu-west-1 --profile personal --since 10m --format short
```

### Cold start is slow
This is normal (~2-4 seconds). The Secrets Manager call is the main contributor. If it becomes a problem, consider using Lambda SnapStart or Provisioned Concurrency.

### "Task timed out after 30 seconds"
The Lambda timeout is 30 seconds. If a request takes longer (e.g., slow DB query), increase the timeout:
```bash
aws lambda update-function-configuration \
  --function-name vizbot-portal-api \
  --timeout 60 \
  --region eu-west-1 --profile personal
```

---

## Useful Commands

### Test the API

```bash
# Health check
curl https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/health

# FastAPI auto-generated docs (Swagger UI)
open https://873b80nvlg.execute-api.eu-west-1.amazonaws.com/docs
```

### View Logs

```bash
# Tail logs in real-time
aws logs tail /aws/lambda/vizbot-portal-api \
  --region eu-west-1 --profile personal --follow

# View last 10 minutes
aws logs tail /aws/lambda/vizbot-portal-api \
  --region eu-west-1 --profile personal --since 10m --format short

# Search for errors
aws logs tail /aws/lambda/vizbot-portal-api \
  --region eu-west-1 --profile personal --since 1h --format short \
  | grep -i error
```

### Inspect Lambda

```bash
# Get full function configuration
aws lambda get-function-configuration \
  --function-name vizbot-portal-api \
  --region eu-west-1 --profile personal

# Get environment variables only
aws lambda get-function-configuration \
  --function-name vizbot-portal-api \
  --region eu-west-1 --profile personal \
  --query "Environment.Variables" --output json

# Get function size and runtime
aws lambda get-function \
  --function-name vizbot-portal-api \
  --region eu-west-1 --profile personal \
  --query "{Size:Configuration.CodeSize,Memory:Configuration.MemorySize,Timeout:Configuration.Timeout,Runtime:Configuration.Runtime}"
```

### Inspect API Gateway

```bash
# Get API details
aws apigatewayv2 get-api \
  --api-id 873b80nvlg \
  --region eu-west-1 --profile personal

# Get CORS config
aws apigatewayv2 get-api \
  --api-id 873b80nvlg \
  --region eu-west-1 --profile personal \
  --query "CorsConfiguration"

# List routes
aws apigatewayv2 get-routes \
  --api-id 873b80nvlg \
  --region eu-west-1 --profile personal

# Update CORS (add new origin)
aws apigatewayv2 update-api \
  --api-id 873b80nvlg \
  --cors-configuration 'AllowOrigins=https://portal.vizbot.co,https://field.vizbot.co,http://localhost:5173,http://localhost:5174,AllowMethods=*,AllowHeaders=*,AllowCredentials=true' \
  --region eu-west-1 --profile personal
```

### Database Migrations

Alembic migrations run locally (not on Lambda) because they need direct DB access and are a one-time operation:

```bash
# Generate a new migration
alembic revision --autogenerate -m "description"

# Run migrations
alembic upgrade head

# Check current migration version
alembic current
```

---

## Cost Estimate

| Service | Free Tier | After Free Tier |
|---------|-----------|-----------------|
| **Lambda** | 1M requests + 400,000 GB-seconds/month | $0.20 per 1M requests + $0.0000166667 per GB-second |
| **API Gateway** | 1M HTTP API calls/month (12 months) | $1.00 per 1M requests |
| **Secrets Manager** | None | $0.40 per secret/month (~$0.80 for 2 secrets) |
| **CloudWatch Logs** | 5 GB ingested/month | $0.50 per GB |
| **Aurora Serverless** | Scales to zero when idle | ~$0.06 per ACU-hour when active |

At 512 MB memory, the Lambda free tier covers ~780,000 invocations/month. **Estimated total for low traffic: <$2/month** (mostly Secrets Manager).

---

## AWS Account Details

| Detail | Value |
|--------|-------|
| **Account ID** | 717703978334 |
| **IAM User** | apurv_nigam |
| **CLI Profile** | `--profile personal` |
| **Region** | eu-west-1 (Ireland) |

## Related Resources

| Resource | Details |
|----------|---------|
| **portal.vizbot.co** | Frontend (S3 + CloudFront `E2ZFV4CW9Y78CR`) |
| **field.vizbot.co** | Field app (S3 + CloudFront `E2EM8H1XHV72JH`) |
| **vizbot.co** | Main VizBot app (S3 + CloudFront `E1TF69KJ0946CV`) |
| **Auth0 Tenant** | `annotate-vizbot-dev.uk.auth0.com` |
| **Auth0 SPA Client ID** | `N36v7qbNN71KO0SAOM2o6Eo0vpRYB86h` (shared by portal + field) |
