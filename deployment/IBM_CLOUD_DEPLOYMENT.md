# IntelliShop AI — IBM Cloud Deployment Guide

## Overview

This guide covers deploying IntelliShop AI on IBM Cloud using only eligible free/lite resources.

> ⚠️ **REQUIRES VERIFICATION**: IBM Cloud free-tier availability, limits and regions change.
> Always verify current pricing at https://cloud.ibm.com/catalog before provisioning resources.
> This project is designed for IBM Cloud Lite/free allocations but cannot guarantee perpetual free status.

---

## Architecture (Free-Tier)

```
Browser → Next.js (Vercel/static) → FastAPI (IBM Code Engine) → SQLite / IBM Cloudant Lite
                                           ↓
                                   IBM watsonx.ai (Lite)
                                   IBM Watson NLU (Lite)
```

---

## Step 1: IBM Cloud Account Setup

1. Go to https://cloud.ibm.com/registration
2. Create a free IBM Cloud account (no credit card required for Lite plan)
3. Verify your email address
4. Note: Lite plan has resource limits. Do NOT upgrade to Pay-As-You-Go.

---

## Step 2: IBM watsonx.ai Setup (REQUIRES VERIFICATION)

> IBM watsonx.ai Lite plan availability varies by account and region.
> If unavailable, the app automatically falls back to demo mode.

1. Go to IBM Cloud Catalog → watsonx.ai Studio
2. Create a **Lite** instance (if available in your region)
3. Create a new project
4. Get your API key:
   - IBM Cloud → Manage → Access (IAM) → API keys → Create
5. Get your Project ID from the watsonx.ai project settings
6. Recommended model: `ibm/granite-13b-chat-v2` (smallest suitable model)

Set in `backend/.env`:
```
IBM_WATSONX_API_KEY=your_api_key
IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com
IBM_WATSONX_PROJECT_ID=your_project_id
IBM_WATSONX_MODEL_ID=ibm/granite-13b-chat-v2
```

**If unavailable**: App runs in demo mode automatically. Set `DEMO_MODE=true`.

---

## Step 3: IBM Watson NLU Setup (REQUIRES VERIFICATION)

> Watson NLU Lite plan: approximately 30,000 NLU items/month (REQUIRES VERIFICATION).

1. IBM Cloud Catalog → Watson Natural Language Understanding
2. Select **Lite** plan
3. Create instance → Get credentials
4. Copy API key and service URL

Set in `backend/.env`:
```
IBM_NLU_API_KEY=your_nlu_api_key
IBM_NLU_URL=https://api.us-south.natural-language-understanding.watson.cloud.ibm.com
```

**If unavailable**: App uses TextBlob (local, zero-cost) automatically.

---

## Step 4: Database Setup

### Option A: SQLite (Default — Zero Cost)

No setup needed. SQLite is the default and runs locally.
```
DATABASE_URL=sqlite:///./intellishop.db
```

### Option B: IBM Cloudant Lite (REQUIRES VERIFICATION)

> Cloudant Lite: 1GB storage, 20 reads/writes per second (REQUIRES VERIFICATION).

1. IBM Cloud Catalog → IBM Cloudant
2. Select **Lite** plan
3. Create instance → Get credentials
4. Update `DATABASE_URL` to use a SQLAlchemy-compatible Cloudant adapter

**Recommendation**: Use SQLite for hackathon/demo. Migrate to Cloudant for production.

---

## Step 5: IBM Code Engine Deployment (REQUIRES VERIFICATION)

> IBM Code Engine free tier (REQUIRES VERIFICATION — check current IBM Cloud pricing).

### Deploy Backend

```bash
# Install IBM Cloud CLI
curl -fsSL https://clis.cloud.ibm.com/install/linux | sh

# Login
ibmcloud login

# Target Code Engine project
ibmcloud ce project create --name intellishop-ai
ibmcloud ce project select --name intellishop-ai

# Create application
ibmcloud ce application create \
  --name intellishop-backend \
  --image icr.io/your-namespace/intellishop-backend:latest \
  --port 8000 \
  --min-scale 0 \
  --max-scale 1 \
  --env IBM_WATSONX_API_KEY=your_key \
  --env IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com \
  --env IBM_WATSONX_PROJECT_ID=your_project_id \
  --env IBM_NLU_API_KEY=your_nlu_key \
  --env IBM_NLU_URL=https://api.us-south.natural-language-understanding.watson.cloud.ibm.com \
  --env SECRET_KEY=your_secure_random_key \
  --env CLOUD_MODE=FREE_ONLY \
  --env DATABASE_URL=sqlite:///./intellishop.db
```

### Build and push Docker image

```bash
# From backend/ directory
docker build -t intellishop-backend .
docker tag intellishop-backend icr.io/your-namespace/intellishop-backend:latest
docker push icr.io/your-namespace/intellishop-backend:latest
```

**Alternative**: Deploy on Render.com or Railway.app (free tiers, no IBM Cloud required for demo).

---

## Step 6: Frontend Deployment

### Option A: Vercel (Recommended — Free)

```bash
cd frontend
npm install
vercel deploy
# Set environment variable:
# NEXT_PUBLIC_API_URL=https://your-backend-url
```

### Option B: IBM Static Web Files (REQUIRES VERIFICATION)

1. Build: `npm run build && npm run export`
2. Upload to IBM Cloud Object Storage static website hosting

---

## Step 7: Environment Variables

### Backend (`backend/.env`)

```
CLOUD_MODE=FREE_ONLY
IBM_WATSONX_API_KEY=
IBM_WATSONX_URL=https://us-south.ml.cloud.ibm.com
IBM_WATSONX_PROJECT_ID=
IBM_WATSONX_MODEL_ID=ibm/granite-13b-chat-v2
IBM_NLU_API_KEY=
IBM_NLU_URL=https://api.us-south.natural-language-understanding.watson.cloud.ibm.com
DATABASE_URL=sqlite:///./intellishop.db
SECRET_KEY=generate_a_random_32char_secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
UPLOAD_DIR=./uploads
MAX_IMAGE_SIZE_MB=5
MAX_SEARCH_RESULTS=20
MAX_PRODUCT_COMPARISON=5
MAX_RETRIES=3
CACHE_ENABLED=true
DEMO_MODE=false
ALLOWED_ORIGINS=https://your-frontend-domain.vercel.app
```

### Frontend (`frontend/.env.local`)

```
NEXT_PUBLIC_API_URL=https://your-backend-url
```

---

## Step 8: Local Development

```bash
# Clone / navigate to project
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your IBM credentials (or leave empty for demo mode)
uvicorn app.main:app --reload --port 8000

# New terminal
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
# Open http://localhost:3000
```

---

## Step 9: Running Tests

```bash
cd backend

# Run all tests (59 tests)
python -c "
import sys, types
sys.modules['langsmith'] = types.ModuleType('langsmith')
import pytest; sys.exit(pytest.main(['tests/', '-v', '--tb=short']))
"
```

---

## Step 10: Resource Monitoring

### IBM Cloud Console

1. https://cloud.ibm.com/resources — View all resources
2. watsonx.ai Studio → Usage — Monitor token consumption
3. Watson NLU → Service credentials — Monitor API calls

### Application Logs

```bash
# Code Engine logs
ibmcloud ce application logs --application intellishop-backend

# Local logs
uvicorn app.main:app --log-level info
```

---

## Step 11: Cleanup (Important — Prevent Unexpected Charges)

```bash
# Delete Code Engine application
ibmcloud ce application delete --name intellishop-backend --force

# Delete Code Engine project
ibmcloud ce project delete --name intellishop-ai --force

# Verify resources deleted
ibmcloud resource service-instances
```

---

## IBM Cloud Services Summary

| Service | Plan | Status |
|---------|------|--------|
| watsonx.ai | Lite | REQUIRES VERIFICATION |
| Watson NLU | Lite | REQUIRES VERIFICATION |
| Code Engine | Free tier | REQUIRES VERIFICATION |
| SQLite (local) | Free | ✓ Confirmed zero cost |
| Vercel (frontend) | Hobby | ✓ Free |

---

## Fallback Architecture

If any IBM Cloud service is unavailable:

| Service | Fallback |
|---------|---------|
| watsonx.ai | Local keyword-based intent extraction + demo responses |
| Watson NLU | TextBlob (local sentiment analysis) |
| IBM database | SQLite (local) |
| IBM storage | Local filesystem (`./uploads`) |

The app **never fails completely** — fallback mode is always active.
