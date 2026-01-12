#!/bin/bash
set -e

# Configuration
PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-your-project-id}"
REGION="asia-northeast1"
SERVICE_NAME="fermi-gen"

echo "🚀 Deploying Fermi Auto to Cloud Run..."
echo "   Project: $PROJECT_ID"
echo "   Region: $REGION"
echo "   Service: $SERVICE_NAME"

# Load .env if exists
if [ -f .env ]; then
  echo "📄 Loading configuration from .env..."
  export $(grep -v '^#' .env | xargs)
fi

# Check for API Key
if [ -z "$GEMINI_API_KEY" ]; then
    echo "❌ Error: GEMINI_API_KEY is not set."
    echo "   Please export GEMINI_API_KEY='your-api-key' before running this script."
    exit 1
fi

# --- 7. Create GCS Bucket for Assets (Persistence) ---
PROJECT_ID=$(gcloud config get-value project)
BUCKET_NAME="fermi-assets-${PROJECT_ID}"
REGION="asia-northeast1"

echo "🪣 Checking/Creating GCS Bucket: ${BUCKET_NAME}..."
if ! gcloud storage buckets describe "gs://${BUCKET_NAME}" &>/dev/null; then
  gcloud storage buckets create "gs://${BUCKET_NAME}" --location="${REGION}"
  echo "✅ Bucket created."
else
  echo "✅ Bucket exists."
fi

# Ensure service account has access (usually owner has, but good to be explicit if needed, currently skipping)

# --- 8. Deploy to Cloud Run ---
echo "🚀 Deploying Fermi Auto to Cloud Run..."
gcloud run deploy "$SERVICE_NAME" \
  --quiet \
  --source . \
  --platform managed \
  --region "$REGION" \
  --allow-unauthenticated \
  --set-env-vars "GEMINI_API_KEY=${GEMINI_API_KEY},VOICEVOX_BASE_URL=${VOICEVOX_BASE_URL},GCS_BUCKET_NAME=${BUCKET_NAME},USE_MOCK_DB=false" \
  --cpu 2 \
  --no-cpu-throttling \
  --memory 4Gi \
  --timeout 3600

echo "✅ Deployment complete!"
echo ""
echo "🔗 Service URL:"
gcloud run services describe $SERVICE_NAME \
  --region $REGION \
  --format 'value(status.url)'
