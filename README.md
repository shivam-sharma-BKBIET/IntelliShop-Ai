# IntelliShop AI

**"Search Smarter. Compare Better. Buy at the Right Time."**

An **agentic, multimodal, personalized, explainable** shopping assistant built on **IBM watsonx.ai** and IBM Cloud services.

---

## Features

| Feature | Status |
|---------|--------|
| IBM watsonx.ai integration (Granite model) | ✅ with demo fallback |
| IBM Watson NLU integration | ✅ with TextBlob fallback |
| Intent extraction agent | ✅ |
| Multi-source product search | ✅ |
| Text / Image / Voice search | ✅ |
| Product comparison (up to 5) | ✅ |
| Review intelligence + fake-review risk | ✅ |
| Price intelligence + 30-day history | ✅ |
| Buy Now / Wait / Monitor recommendation | ✅ |
| Sustainability score | ✅ |
| Trend engine | ✅ |
| Personalized ranking | ✅ |
| Explainable recommendations | ✅ |
| Shopping lists | ✅ |
| Price alerts | ✅ |
| AI Chat (conversational) | ✅ |
| Shopping Pulse Dashboard | ✅ |
| Source traceability | ✅ |
| Hallucination guardrails | ✅ |
| Prompt injection protection | ✅ |
| JWT authentication | ✅ |
| Free-tier cost protection | ✅ |
| Demo mode (fully functional) | ✅ |
| 59 automated tests (all passing) | ✅ |
| IBM Cloud deployment guide | ✅ |

---

## Architecture

```
Frontend (Next.js + TypeScript)
         ↓  HTTP/REST
Backend (FastAPI + Python)
         ↓
  ┌──────────────────────────────────┐
  │        Agent Orchestrator        │
  ├────────────┬─────────────────────┤
  │ Intent     │ Search Agent        │
  │ Agent      │ Review Agent        │
  │            │ Price Agent         │
  │            │ Sustainability Agent│
  │            │ Trend Agent         │
  │            │ Recommendation Agent│
  │            │ Buy/Wait Agent      │
  └────────────┴─────────────────────┘
         ↓
  IBM watsonx.ai (Lite) / Demo fallback
  IBM Watson NLU (Lite) / TextBlob fallback
         ↓
  SQLite / IBM Cloudant Lite
```

---

## Project Structure

```
intellishop-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              FastAPI application
│   │   ├── config.py            Settings + cost guardrails
│   │   ├── database.py          SQLAlchemy + SQLite
│   │   ├── models.py            ORM models
│   │   ├── schemas.py           Pydantic v2 schemas
│   │   ├── security.py          JWT + prompt injection protection
│   │   ├── routers/
│   │   │   ├── search.py        Text/image/voice search + trends
│   │   │   ├── products.py      Product detail + intelligence
│   │   │   ├── recommendations.py Recommendations + compare
│   │   │   ├── chat.py          AI conversational chat
│   │   │   ├── auth.py          Register/login/preferences
│   │   │   ├── shopping_list.py Shopping lists CRUD
│   │   │   └── price_alerts.py  Price alerts CRUD
│   │   └── services/
│   │       ├── watsonx_service.py   IBM watsonx.ai + demo fallback
│   │       ├── nlu_service.py       IBM Watson NLU + TextBlob fallback
│   │       ├── product_service.py   Product data + scoring
│   │       └── recommendation_service.py  Ranking + buy/wait logic
│   ├── tests/
│   │   └── test_main.py         59 unit + integration tests
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── pages/
│   │   ├── index.tsx            Landing page
│   │   ├── search.tsx           AI search (text/image/voice)
│   │   ├── compare.tsx          Side-by-side comparison
│   │   ├── dashboard.tsx        Shopping Pulse Dashboard
│   │   ├── chat.tsx             AI Chat
│   │   ├── lists.tsx            Shopping lists
│   │   ├── alerts.tsx           Price alerts
│   │   ├── login.tsx            Auth
│   │   └── product/[id].tsx     Product detail
│   ├── components/
│   │   └── ProductCard.tsx
│   ├── services/
│   │   └── api.ts               API client
│   └── styles/
│       └── globals.css
│
└── deployment/
    └── IBM_CLOUD_DEPLOYMENT.md
```

---

## Quick Start

### Backend

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Optionally add IBM credentials to .env
uvicorn app.main:app --reload --port 8000
# API docs: http://localhost:8000/docs
```

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
# Open: http://localhost:3000
```

### Run Tests

```bash
cd backend
python -c "
import sys, types
sys.modules['langsmith'] = types.ModuleType('langsmith')
import pytest; sys.exit(pytest.main(['tests/', '-v']))
"
# Expected: 59 passed
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/search` | Text search with intent extraction |
| POST | `/api/multimodal-search` | Image search |
| POST | `/api/voice-search` | Voice transcript search |
| POST | `/api/recommend` | Personalized recommendations |
| POST | `/api/compare` | Side-by-side comparison |
| GET | `/api/products` | List all products |
| GET | `/api/products/{id}` | Product details |
| GET | `/api/products/{id}/review-analysis` | Review intelligence |
| GET | `/api/products/{id}/price-intelligence` | Price history + trends |
| GET | `/api/products/{id}/sustainability` | Sustainability score |
| GET | `/api/products/{id}/trend` | Trend signals |
| GET | `/api/trends` | Trending products |
| POST | `/api/chat` | AI chat |
| POST | `/api/auth/register` | User registration |
| POST | `/api/auth/login` | Login |
| GET | `/api/price-alerts` | Get alerts |
| POST | `/api/price-alerts` | Create alert |
| GET | `/api/shopping-lists` | Get lists |
| POST | `/api/shopping-lists` | Create list |
| GET | `/health` | Health check |
| GET | `/api/info` | Service status + cost info |

---

## COST SAFETY

**Designed to operate within eligible IBM Cloud Lite/free allocations.**
Actual availability and limits depend on IBM Cloud account, region and current pricing.

### Services Used

| Service | Why | Free Allocation | Notes |
|---------|-----|-----------------|-------|
| IBM watsonx.ai | LLM for intent + recommendations | Lite plan tokens | REQUIRES VERIFICATION |
| IBM Watson NLU | Sentiment + keyword analysis | ~30K items/month | REQUIRES VERIFICATION |
| SQLite | Local database | Free (local) | Zero cost |
| Local filesystem | File uploads | Free (local) | Zero cost |

### Guardrails

- `CLOUD_MODE=FREE_ONLY` — default setting, prevents paid service use
- `MAX_SEARCH_RESULTS=20` — limits per-request API calls
- `MAX_PRODUCT_COMPARISON=5` — limits comparison calls
- `MAX_RETRIES=3` — prevents runaway retries
- `CACHE_ENABLED=true` — reduces duplicate API calls
- Automatic fallback to demo mode if any service is unavailable
- Never claims `100% free forever` — IBM Cloud pricing can change

### How to Prevent Unexpected Charges

1. Keep `CLOUD_MODE=FREE_ONLY` in `.env`
2. Monitor watsonx.ai token usage in IBM Cloud console
3. Monitor Watson NLU item count in IBM Cloud console
4. Delete IBM Cloud resources when not in use (see deployment guide)
5. Never upgrade Lite plans to Standard/Plus without explicit intent

---

## Security

- JWT authentication with bcrypt password hashing
- Prompt injection protection (external product content sanitized)
- Input validation on all endpoints
- File size + type validation for image uploads
- Rate limiting (slowapi)
- No API keys in frontend code
- No hardcoded credentials
- Secure logging (no secrets logged)

---

## Hackathon Demo Scenario

Query: *"Best laptop under ₹70,000 for AI/ML development with 16GB RAM, good battery, sustainable"*

Pipeline:
```
User Query
    ↓ Intent Agent: category=laptop, budget=70000, ram=16GB, use_case=AI/ML, sustainability=true
    ↓ Search Agent: filters DEMO_PRODUCTS by category + budget + specs
    ↓ Review Agent: analyzes sentiment + trust scores
    ↓ Price Agent: generates 30-day history + trend
    ↓ Sustainability Agent: scores based on certifications
    ↓ Ranking Engine: weighted score (preference + spec + value + quality)
    ↓ Buy/Wait Agent: BUY_NOW if rating ≥ 4.0 + trust ≥ 70 + within budget + discount/trending
    ↓ Explanation: IBM watsonx.ai or demo reasoning
    ↓ Response: ranked recommendations with full explainability
```

---

## IBM Cloud Compliance

This project:
- ✅ Uses IBM watsonx.ai (Lite) as the primary AI service
- ✅ Uses IBM Watson NLU (Lite) for review analysis  
- ✅ Falls back gracefully if IBM services are unavailable
- ✅ Never silently enables paid services
- ✅ Never fabricates product data
- ✅ Never exposes IBM API keys
- ✅ Documents all REQUIRES VERIFICATION items clearly
- ✅ Is deployable on IBM Code Engine (Lite/free tier — REQUIRES VERIFICATION)

---

*Built for IBM hackathon — IBM Cloud First, Free-Tier Safe, Agentic, Multimodal, Explainable.*
