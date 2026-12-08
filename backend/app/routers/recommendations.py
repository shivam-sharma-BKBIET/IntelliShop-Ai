from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import uuid, time, logging
from ..database import get_db
from ..schemas import (
    RecommendRequest, RecommendResponse, IntentSchema,
    CompareRequest, ProductSchema,
)
from ..services.watsonx_service import watsonx_service
from ..services.recommendation_service import recommendation_service
from ..services.product_service import product_service
from ..config import settings
from ..security import validate_user_input, get_current_user_optional
from .. import models

router = APIRouter(prefix="/api", tags=["recommendations"])
logger = logging.getLogger(__name__)


@router.post("/recommend", response_model=RecommendResponse)
async def get_recommendations(
    request: RecommendRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_optional),
):
    start = time.time()
    request_id = str(uuid.uuid4())
    query = validate_user_input(request.query)
    if not query:
        raise HTTPException(status_code=400, detail="Invalid search query")
    intent_data = watsonx_service.extract_intent(query)
    # Merge user preferences
    if request.preferences:
        if request.preferences.get("budget"):
            try:
                intent_data["budget"] = float(request.preferences["budget"])
            except (ValueError, TypeError):
                pass
        if request.preferences.get("brands"):
            intent_data["brands"] = request.preferences["brands"]
    # Merge saved user preferences from profile
    if current_user and current_user.preferences:
        prefs = current_user.preferences
        if prefs.get("budget") and not intent_data.get("budget"):
            intent_data["budget"] = prefs["budget"]
        if prefs.get("preferred_brands") and not intent_data.get("brands"):
            intent_data["brands"] = prefs["preferred_brands"]
    intent_data = watsonx_service._normalise_intent(intent_data)
    intent = IntentSchema(**intent_data)
    max_results = min(request.max_results, settings.MAX_PRODUCT_COMPARISON)
    recommendations = recommendation_service.generate_recommendations(intent, max_results=max_results, db=db)
    exec_ms = int((time.time() - start) * 1000)
    return RecommendResponse(
        query=query, intent=intent, recommendations=recommendations,
        demo_mode=watsonx_service.demo_mode,
        request_id=request_id, execution_time_ms=exec_ms,
    )


@router.post("/compare", response_model=list[ProductSchema])
async def compare_products(request: CompareRequest, db: Session = Depends(get_db)):
    unique_ids = list(dict.fromkeys(request.product_ids))
    if len(unique_ids) < 2:
        raise HTTPException(status_code=400, detail="Select at least 2 distinct products to compare")
    if len(unique_ids) > settings.MAX_PRODUCT_COMPARISON:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {settings.MAX_PRODUCT_COMPARISON} products can be compared",
        )
    products = []
    not_found = []
    for pid in unique_ids:
        p = product_service.get_product_by_id(pid, db=db)
        if p:
            products.append(ProductSchema(**{k: v for k, v in p.items() if not k.startswith("_")}))
        else:
            not_found.append(pid)
    if not products:
        raise HTTPException(status_code=404, detail="No matching products found")
    return products
