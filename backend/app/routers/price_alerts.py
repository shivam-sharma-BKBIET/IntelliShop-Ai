from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import uuid
from ..database import get_db
from ..schemas import PriceAlertCreate
from ..security import get_current_user_or_public
from ..services.product_service import product_service
from .. import models

router = APIRouter(prefix="/api/price-alerts", tags=["price-alerts"])


@router.get("")
async def get_alerts(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    alerts = (
        db.query(models.PriceAlert)
        .filter(models.PriceAlert.user_id == current_user.id)
        .all()
    )
    changed = False
    results = []
    for a in alerts:
        prod = product_service.get_product_by_id(a.product_id, db=db)
        lowest_store_price = None
        best_store = None
        if prod:
            store_info = product_service.get_cross_store_prices(prod, db=db)
            lowest_store_price = store_info.get("lowest_price")
            best_store = store_info.get("best_store")
            candidate_prices = [p for p in [prod.get("price"), lowest_store_price] if p is not None and p > 0]
            if candidate_prices:
                effective_current = min(candidate_prices)
                if a.is_active and not a.triggered and effective_current <= a.target_price:
                    a.triggered = True
                    a.triggered_at = datetime.now(timezone.utc)
                    changed = True
        results.append({
            "id": a.id,
            "product_id": a.product_id,
            "product_name": prod.get("product_name") if prod else None,
            "brand": prod.get("brand") if prod else None,
            "current_price": prod.get("price") if prod else None,
            "target_price": a.target_price,
            "currency": a.currency,
            "is_active": a.is_active,
            "triggered": a.triggered,
            "lowest_store_price": lowest_store_price,
            "best_store": best_store,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    if changed:
        db.commit()
    return results


@router.post("", status_code=201)
async def create_alert(
    data: PriceAlertCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    prod = product_service.get_product_by_id(data.product_id, db=db)
    if not prod:
        raise HTTPException(status_code=404, detail=f"Product '{data.product_id}' not found")
    alert = models.PriceAlert(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        product_id=data.product_id,
        target_price=data.target_price,
        currency=data.currency,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return {
        "id": alert.id,
        "product_id": alert.product_id,
        "target_price": alert.target_price,
        "currency": alert.currency,
        "is_active": alert.is_active,
    }


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    alert = (
        db.query(models.PriceAlert)
        .filter(models.PriceAlert.id == alert_id,
                models.PriceAlert.user_id == current_user.id)
        .first()
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Price alert not found")
    db.delete(alert)
    db.commit()
