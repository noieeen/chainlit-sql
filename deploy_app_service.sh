#!/bin/bash

# Load environment variables from .env if it exists
if [ -f .env ]; then
  source .env
fi

SUBSCRIPTION="Azure subscription 1"
RESOURCEGROUP="DefaultResourceGroup-SEA"
LOCATION="southeastasia"
PLANNAME="ASP-DefaultResourceGroupSEA-a573"
PLANSKU="F1"
SITENAME="Chainlit"
RUNTIME="PYTHON|3.13"

# login supports device login, username/password, and service principals
# see https://docs.microsoft.com/en-us/cli/azure/?view=azure-cli-latest#az_login
az login
# list all of the available subscriptions
az account list -o table
# set the default subscription for subsequent operations
az account set --subscription $SUBSCRIPTION

# Startup command: run Chainlit, bind to 0.0.0.0:8000
az webapp config set -g $RESOURCEGROUP -n $SITENAME \
  --startup-file "python -m chainlit run app.py --host 0.0.0.0 --port 8000"

# CORS (platform-managed)
# Remove wildcard and set explicit origins; allow credentials
az webapp cors remove -g $RESOURCEGROUP -n $SITENAME --allowed-origins "*"
az webapp cors add -g $RESOURCEGROUP -n $SITENAME --allowed-origins $ALLOWED_ORIGINS
az webapp cors update -g $RESOURCEGROUP -n $SITENAME --allow-credentials true

# Turn on WebSockets (required for live UI updates)
az webapp config set -g $RESOURCEGROUP -n $SITENAME --web-sockets-enabled true

# Example: DB URL + build during deploy
az webapp config appsettings set -g $RESOURCEGROUP -n $SITENAME --settings \
  DATABASE_URL="$DATABASE_URL" \
  CHAINLIT_AUTH_SECRET="$CHAINLIT_AUTH_SECRET"  \
  BUCKET_NAME="$BUCKET_NAME" \
  DEV_AWS_ENDPOINT="$DEV_AWS_ENDPOINT" \
  APP_AWS_REGION="$APP_AWS_REGION" \
  APP_AWS_ACCESS_KEY="$APP_AWS_ACCESS_KEY" \
  APP_AWS_SECRET_KEY="$APP_AWS_SECRET_KEY" \
  SUPABASE_URL="$SUPABASE_URL" \
  AZURE_OPENAI_API_ENDPOINT="$AZURE_OPENAI_API_ENDPOINT" \
  AZURE_OPENAI_API_KEY="$AZURE_OPENAI_API_KEY" \
  AZURE_OPENAI_API_VERSION="$AZURE_OPENAI_API_VERSION" \
  FINE_TUNED_MODEL="$FINE_TUNED_MODEL" \
  ALLOWED_ORIGINS="$ALLOWED_ORIGINS" \
  SCM_DO_BUILD_DURING_DEPLOYMENT=true \
  WEBSITES_PORT=8000

az webapp up --name $SITENAME --resource-group $RESOURCEGROUP --runtime $RUNTIME --plan $PLANNAME --logs