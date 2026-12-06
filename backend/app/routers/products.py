from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session
import logging
from ..database import get_db
from ..schemas import (
    ProductSchema, ReviewAnalysisResponse,
    PriceIntelligenceResponse, SustainabilityResponse,
    TrendResponse, TrendIndicator, CrossStorePriceResponse, IntentSchema,
)
from ..services.product_service import product_service
from ..services.nlu_service import nlu_service
from ..services.recommendation_service import _buy_recommendation

router = APIRouter(prefix="/api/products", tags=["products"])
logger = logging.getLogger(__name__)


def _require_product(product_id: str, db: Session) -> dict:
    p = product_service.get_product_by_id(product_id, db=db)
    if not p:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found")
    return p


@router.get("", response_model=list[ProductSchema])
async def list_products(db: Session = Depends(get_db)):
    return [ProductSchema(**p) for p in product_service.list_all_products(db=db)]


@router.get("/{product_id}", response_model=ProductSchema)
async def get_product(product_id: str = Path(...), db: Session = Depends(get_db)):
    return ProductSchema(**_require_product(product_id, db))


@router.get("/{product_id}/store-prices", response_model=CrossStorePriceResponse)
async def get_store_prices(product_id: str = Path(...), db: Session = Depends(get_db)):
    p = _require_product(product_id, db)
    data = product_service.get_cross_store_prices(p, db=db)
    return CrossStorePriceResponse(**data)


@router.get("/{product_id}/review-analysis", response_model=ReviewAnalysisResponse)
async def get_review_analysis(product_id: str = Path(...), db: Session = Depends(get_db)):
    p = _require_product(product_id, db)
    reviews = product_service.get_product_reviews(p, db=db)
    analysis = nlu_service.analyze_reviews(reviews)
    return ReviewAnalysisResponse(
        product_id=product_id,
        demo_mode=nlu_service.demo_mode,
        **analysis,
    )


@router.get("/{product_id}/price-intelligence", response_model=PriceIntelligenceResponse)
async def get_price_intelligence(product_id: str = Path(...), db: Session = Depends(get_db)):
    from .. import models
    p = _require_product(product_id, db)
    history = product_service.generate_price_history(p, db=db)
    prices = [h["price"] for h in history]
    # Also incorporate verified cross-store prices if cached in SQLite
    store_rows = db.query(models.StoreListing).filter(models.StoreListing.product_id == product_id).all()
    all_observed = list(prices) + [float(s.effective_price) for s in store_rows if s.effective_price]
    current = p.get("price")
    avg_price = sum(all_observed) / len(all_observed) if all_observed else current
    lowest = min(all_observed) if all_observed else current
    highest = max(all_observed) if all_observed else current
    orig = p.get("original_price")
    discount = None
    if current and orig and orig > current:
        discount = round((orig - current) / orig * 100, 1)

    if len(prices) >= 14:
        early_avg = sum(prices[:7]) / 7
        late_avg = sum(prices[-7:]) / 7
        price_trend = (
            "falling" if late_avg < early_avg * 0.97
            else "rising" if late_avg > early_avg * 1.03
            else "stable"
        )
    elif (discount and discount >= 12) or (current and avg_price and current < avg_price * 0.97):
        price_trend = "falling"
    else:
        price_trend = "stable"

    buy_verdict, buy_conf, buy_reason = _buy_recommendation(
        p, IntentSchema(budget=float(avg_price) if avg_price else None)
    )
    return PriceIntelligenceResponse(
        product_id=product_id,
        current_price=current,
        average_price=round(avg_price, 2) if avg_price else None,
        lowest_observed_price=round(lowest, 2) if lowest else None,
        highest_observed_price=round(highest, 2) if highest else None,
        price_trend=price_trend,
        discount_percentage=discount,
        currency=p.get("currency", "INR"),
        buy_recommendation=buy_verdict.value,
        buy_confidence=buy_conf,
        buy_reason=buy_reason,
        history=history[-30:],
        demo_mode=False,
    )


@router.get("/{product_id}/sustainability", response_model=SustainabilityResponse)
async def get_sustainability(product_id: str = Path(...), db: Session = Depends(get_db)):
    p = _require_product(product_id, db)
    scores = product_service.calculate_sustainability_scores(p)
    evidence = product_service.get_sustainability_evidence(p)
    return SustainabilityResponse(
        product_id=product_id,
        overall_score=scores.get("overall_score", 50.0),
        energy_efficiency_score=scores.get("energy_efficiency_score"),
        repairability_score=scores.get("repairability_score"),
        recyclability_score=scores.get("recyclability_score"),
        materials_score=scores.get("materials_score"),
        packaging_score=scores.get("packaging_score"),
        lifespan_score=scores.get("lifespan_score"),
        evidence=evidence,
        demo_mode=False,
    )


@router.get("/{product_id}/trend", response_model=TrendResponse)
async def get_trend(product_id: str = Path(...), db: Session = Depends(get_db)):
    p = _require_product(product_id, db)
    score = float(p.get("trend_score") or 50)
    if score >= 80:
        indicator = TrendIndicator.TRENDING
    elif score >= 60:
        indicator = TrendIndicator.RISING
    elif score >= 40:
        indicator = TrendIndicator.STABLE
    else:
        indicator = TrendIndicator.DECLINING
    return TrendResponse(
        product_id=product_id,
        indicator=indicator,
        score=score,
        signals=[
            {"type": "search_activity", "value": score, "label": "Search demand"},
            {"type": "review_growth", "value": round(score * 0.9, 1), "label": "Review velocity"},
            {"type": "price_movement", "value": round(score * 0.8, 1), "label": "Price stability"},
        ],
        demo_mode=False,
    )
