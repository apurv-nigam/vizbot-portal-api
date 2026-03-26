#!/bin/bash
set -euo pipefail

FUNCTION_NAME="vizbot-portal-api"
REGION="eu-west-1"
AWS_PROFILE="personal"
ROLE_ARN="arn:aws:iam::717703978334:role/vizbot-portal-api-lambda-role"

cd "$(dirname "$0")"

echo "=== Deploying $FUNCTION_NAME ==="

# Clean previous build
rm -rf .build lambda.zip

# Install dependencies into .build/
echo "Installing dependencies..."
pip install -r requirements.txt -t .build --quiet --upgrade \
  --platform manylinux2014_x86_64 --only-binary=:all: --python-version 3.12

# Copy app code
echo "Copying app code..."
cp -r app .build/app

# Remove unnecessary files to reduce package size
find .build -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find .build -type d -name "*.dist-info" -exec rm -rf {} + 2>/dev/null || true
find .build -type d -name "tests" -exec rm -rf {} + 2>/dev/null || true
rm -rf .build/uvicorn .build/websockets .build/watchfiles .build/httptools 2>/dev/null || true

# Create zip
echo "Creating deployment package..."
cd .build
zip -r ../lambda.zip . -q
cd ..

ZIP_SIZE=$(du -h lambda.zip | cut -f1)
echo "Package size: $ZIP_SIZE"

# Check if function exists
if aws lambda get-function --function-name "$FUNCTION_NAME" --region "$REGION" --profile "$AWS_PROFILE" > /dev/null 2>&1; then
  echo "Updating existing function..."
  aws lambda update-function-code \
    --function-name "$FUNCTION_NAME" \
    --zip-file "fileb://lambda.zip" \
    --region "$REGION" \
    --profile "$AWS_PROFILE" \
    --output text \
    --query "FunctionArn"
else
  echo "Creating new function..."
  aws lambda create-function \
    --function-name "$FUNCTION_NAME" \
    --runtime python3.12 \
    --handler app.main.handler \
    --role "$ROLE_ARN" \
    --zip-file "fileb://lambda.zip" \
    --timeout 30 \
    --memory-size 512 \
    --region "$REGION" \
    --profile "$AWS_PROFILE" \
    --environment "Variables={ENVIRONMENT=dev,AUTH0_DOMAIN=annotate-vizbot-dev.uk.auth0.com,AUTH0_AUDIENCE=https://api.annotate-vizbot.com,AWS_REGION_NAME=eu-west-1,DB_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/db-credentials-C3Cjx0,BREVO_SECRET_ARN=arn:aws:secretsmanager:eu-west-1:717703978334:secret:dev/annotation-saas/brevo-api-key-z9vOfE,FRONTEND_URL=https://portal.vizbot.co}" \
    --output text \
    --query "FunctionArn"
fi

# Clean up
rm -rf .build lambda.zip

echo ""
echo "=== Deploy complete ==="
