from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
import uuid, time, logging, os, base64
from typing import Optional
from ..database import get_db
from ..schemas import SearchRequest, SearchResponse, IntentSchema, ProductSchema
from ..services.watsonx_service import watsonx_service
from ..services.product_service import product_service
from ..config import settings
from ..security import validate_user_input

router = APIRouter(prefix="/api", tags=["search"])
logger = logging.getLogger(__name__)


@router.post("/search", response_model=SearchResponse)
async def search_products(request: SearchRequest, db: Session = Depends(get_db)):
    start = time.time()
    request_id = str(uuid.uuid4())
    query = validate_user_input(request.query)
    if not query:
        raise HTTPException(status_code=400, detail="Invalid search query")
    intent_data = watsonx_service.extract_intent(query)
    intent = IntentSchema(**intent_data)
    # Apply explicit filters from request
    if request.filters:
        if "budget" in request.filters:
            try:
                intent.budget = float(request.filters["budget"])
            except (ValueError, TypeError):
                pass
        if "brands" in request.filters and isinstance(request.filters["brands"], list):
            intent.brands = request.filters["brands"]
        if "category" in request.filters:
            intent.category = str(request.filters["category"])
    max_results = min(request.max_results, settings.MAX_SEARCH_RESULTS)
    products_data = product_service.search_products(intent, max_results=max_results, db=db)
    products = []
    for p in products_data:
        p_clean = {k: v for k, v in p.items() if not k.startswith("_")}
        if not p_clean.get("id"):
            p_clean["id"] = str(uuid.uuid4())
        products.append(ProductSchema(**p_clean))
    exec_ms = int((time.time() - start) * 1000)
    return SearchResponse(
        query=query, intent=intent, products=products,
        total=len(products), demo_mode=watsonx_service.demo_mode,
        request_id=request_id, execution_time_ms=exec_ms,
    )


@router.post("/multimodal-search", response_model=SearchResponse)
async def multimodal_search(
    file: Optional[UploadFile] = File(None),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    start = time.time()
    request_id = str(uuid.uuid4())
    search_query = validate_user_input(description or "")
    image_result: dict = {}

    if file:
        # Validate file (allow generic octet-stream only if image extension is valid)
        fname_l = (file.filename or "").lower()
        allowed_ct = ("image/jpeg", "image/jpg", "image/png", "image/webp")
        is_generic_ct = file.content_type in ("", "application/octet-stream", None)
        has_valid_ext = fname_l.endswith((".jpg", ".jpeg", ".png", ".webp"))
        if file.content_type not in allowed_ct and not (is_generic_ct and has_valid_ext):
            raise HTTPException(status_code=400, detail="Only JPEG, PNG, WebP images accepted")
        content = await file.read()
        max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
        if len(content) > max_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"Image exceeds {settings.MAX_IMAGE_SIZE_MB}MB limit",
            )
        # Save temporarily
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        tmp_path = os.path.join(settings.UPLOAD_DIR, f"tmp_{request_id}.jpg")
        try:
            with open(tmp_path, "wb") as f:
                f.write(content)
            # Analyse image
            image_result = watsonx_service.analyze_image(
                description=search_query or None,
                image_bytes=content,
                filename=file.filename,
            )
            if image_result.get("confidence", 0) < 0.4:
                raise HTTPException(
                    status_code=422,
                    detail="Could not reliably identify this product. Please provide a clearer image or add a text description.",
                )
            search_query = image_result.get("suggested_query") or search_query
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    if not search_query:
        raise HTTPException(status_code=400, detail="Provide an image or description")

    intent_data = watsonx_service.extract_intent(search_query)
    if image_result.get("brand") and not intent_data.get("brands"):
        intent_data["brands"] = [image_result["brand"]]
    if image_result.get("category") and not intent_data.get("category"):
        intent_data["category"] = image_result["category"]
    intent_data = watsonx_service._normalise_intent(intent_data)
    intent = IntentSchema(**intent_data)
    products_data = product_service.search_products(intent, max_results=10, db=db)
    products = []
    for p in products_data:
        p_clean = {k: v for k, v in p.items() if not k.startswith("_")}
        if not p_clean.get("id"):
            p_clean["id"] = str(uuid.uuid4())
        products.append(ProductSchema(**p_clean))
    exec_ms = int((time.time() - start) * 1000)
    return SearchResponse(
        query=search_query, intent=intent, products=products,
        total=len(products), demo_mode=watsonx_service.demo_mode,
        request_id=request_id, execution_time_ms=exec_ms,
    )


@router.post("/voice-search", response_model=SearchResponse)
async def voice_search(
    transcript: str = Form(..., min_length=1, max_length=500),
    db: Session = Depends(get_db),
):
    """Voice search: frontend sends browser Web Speech API transcript."""
    start = time.time()
    request_id = str(uuid.uuid4())
    query = validate_user_input(transcript)
    if not query:
        raise HTTPException(status_code=400, detail="Empty voice transcript")
    intent_data = watsonx_service.extract_intent(query)
    intent = IntentSchema(**intent_data)
    products_data = product_service.search_products(intent, max_results=10, db=db)
    products = []
    for p in products_data:
        p_clean = {k: v for k, v in p.items() if not k.startswith("_")}
        if not p_clean.get("id"):
            p_clean["id"] = str(uuid.uuid4())
        products.append(ProductSchema(**p_clean))
    exec_ms = int((time.time() - start) * 1000)
    return SearchResponse(
        query=query, intent=intent, products=products,
        total=len(products), demo_mode=watsonx_service.demo_mode,
        request_id=request_id, execution_time_ms=exec_ms,
    )


@router.get("/search/suggest", response_model=list[str])
async def get_suggestions(q: str = Query(..., min_length=1, max_length=100), db: Session = Depends(get_db)):
    from .. import models
    q_clean = q.strip()
    q_lower = q_clean.lower()
    suggestions = [
        "Best laptop under ₹70,000 for AI/ML",
        "Apple iPhone 17 Pro",
        "Samsung Galaxy S26 Ultra",
        "Sony WH-1000XM5 headphones",
        "Nike running shoes",
        "MacBook Air M5",
        "OnePlus 13 5G smartphone",
        "4K QLED TV under ₹1 lakh",
        "Sustainable electronics",
        "Best value laptop for students",
    ]
    out: list[str] = []
    seen: set[str] = set()
    # Live SQLite product name suggestions first (skip accessory noise unless query asks for accessories)
    acc_cues = ("case", "cover", "bag", "charger", "cable", "keyboard", "mouse", "strap", "adapter", "glass")
    wants_acc = any(w in q_lower for w in acc_cues)
    if db is not None:
        q_db = db.query(models.Product.product_name).filter(models.Product.product_name.ilike(f"%{q_clean}%"))
        if not wants_acc:
            q_db = q_db.filter(models.Product.category != "accessories")
        rows = q_db.order_by(models.Product.last_updated.desc()).limit(10).all()
        for (name,) in rows:
            short = " ".join((name or "").split()[:6]).rstrip(" -:|,(")
            if short and short.lower() not in seen:
                seen.add(short.lower())
                out.append(short)
                if len(out) >= 5:
                    return out
    for s in suggestions:
        if q_lower in s.lower() and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
            if len(out) >= 5:
                break
    return out[:5]


@router.get("/trends", response_model=list[dict])
async def get_trending(db: Session = Depends(get_db)):
    all_products = product_service.list_all_products(db=db)
    trending = sorted(all_products, key=lambda p: p.get("trend_score") or 0, reverse=True)[:6]
    return [
        {
            "product_id": p["id"],
            "product_name": p["product_name"],
            "brand": p["brand"],
            "price": p["price"],
            "currency": p["currency"],
            "trend_score": p["trend_score"],
            "rating": p["rating"],
            "category": p["category"],
        }
        for p in trending
    ]
