from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
import logging
import os
import threading
import time
from .config import settings
from .database import engine, Base, SessionLocal, ensure_database_ready
from . import models  # noqa: F401 — ensure models are registered
from .routers import search, products, recommendations, chat, auth, shopping_list, price_alerts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


def _warm_catalog_background() -> None:
    """Seed empty SQLite DB in a background thread after giving any initial user request priority."""
    time.sleep(3.5)
    db = SessionLocal()
    try:
        from .services.product_service import product_service
        product_service.warm_live_catalog_if_empty(db)
    except Exception as exc:
        logger.warning("Background live catalog warm-up skipped: %s", exc)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ────────────────────────────────────────────────────────────
    logger.info("Starting IntelliShop AI Backend (CLOUD_MODE=%s)", settings.CLOUD_MODE)
    ensure_database_ready()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    # Run catalog warm-up asynchronously so cloud platforms (Render/Code Engine) bind $PORT immediately
    threading.Thread(target=_warm_catalog_background, daemon=True, name="catalog-warmup").start()
    logger.info("Database initialised: %s", settings.DATABASE_URL)

    from .services.watsonx_service import watsonx_service
    from .services.nlu_service import nlu_service
    logger.info(
        "Service status — watsonx.ai demo=%s | Watson NLU demo=%s",
        watsonx_service.demo_mode,
        nlu_service.demo_mode,
    )
    yield
    # ── Shutdown ───────────────────────────────────────────────────────────
    logger.info("IntelliShop AI Backend shutting down.")


app = FastAPI(
    title="IntelliShop AI",
    description=(
        "Intelligent Shopping Assistant powered by IBM watsonx.ai. "
        "Designed to operate within IBM Cloud Lite/free allocations. "
        "Actual availability depends on your IBM Cloud account and region."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# ── CORS ───────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_allowed_origins(),
    allow_origin_regex=r"https://.*\.vercel\.app|http://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global error handlers ──────────────────────────────────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": "An unexpected error occurred. Please try again.",
            "fallback_used": True,
            "demo_mode": settings.DEMO_MODE,
        },
    )


# ── Routers ────────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(search.router)
app.include_router(products.router)
app.include_router(recommendations.router)
app.include_router(chat.router)
app.include_router(shopping_list.router)
app.include_router(price_alerts.router)


# ── Health / info ──────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    return {
        "status": "ok",
        "cloud_mode": settings.CLOUD_MODE,
        "demo_mode": settings.DEMO_MODE,
        "version": "1.0.0",
    }


@app.get("/api/info")
def api_info():
    from .config import ALLOWED_SERVICES
    return {
        "project": "IntelliShop AI",
        "version": "1.0.0",
        "cloud_mode": settings.CLOUD_MODE,
        "services": {
            name: {
                "enabled": svc.get("enabled"),
                "plan": svc.get("plan"),
                "requires_verification": svc.get("requires_verification", False),
            }
            for name, svc in ALLOWED_SERVICES.items()
        },
        "cost_safety": (
            "Designed to operate within IBM Cloud Lite/free allocations. "
            "Actual availability and limits depend on IBM Cloud account, region, and current pricing."
        ),
    }
