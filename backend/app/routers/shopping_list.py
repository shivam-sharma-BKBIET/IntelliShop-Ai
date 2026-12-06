from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import uuid
from ..database import get_db
from ..schemas import ShoppingListCreate, ShoppingListUpdate
from ..security import get_current_user_or_public
from .. import models

router = APIRouter(prefix="/api/shopping-lists", tags=["shopping-lists"])


@router.get("")
async def get_lists(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    lists = (
        db.query(models.ShoppingList)
        .filter(models.ShoppingList.user_id == current_user.id)
        .all()
    )
    return [
        {
            "id": sl.id, "name": sl.name,
            "items": sl.items or [],
            "created_at": sl.created_at.isoformat() if sl.created_at else None,
        }
        for sl in lists
    ]


@router.post("", status_code=201)
async def create_list(
    data: ShoppingListCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    sl = models.ShoppingList(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        name=data.name,
        items=data.items,
    )
    db.add(sl)
    db.commit()
    db.refresh(sl)
    return {"id": sl.id, "name": sl.name, "items": sl.items}


@router.put("/{list_id}")
async def update_list(
    list_id: str,
    data: ShoppingListUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    sl = (
        db.query(models.ShoppingList)
        .filter(models.ShoppingList.id == list_id,
                models.ShoppingList.user_id == current_user.id)
        .first()
    )
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    if data.name is not None:
        sl.name = data.name
    if data.items is not None:
        sl.items = data.items
    db.commit()
    return {"id": sl.id, "name": sl.name, "items": sl.items}


@router.delete("/{list_id}", status_code=204)
async def delete_list(
    list_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user_or_public),
):
    sl = (
        db.query(models.ShoppingList)
        .filter(models.ShoppingList.id == list_id,
                models.ShoppingList.user_id == current_user.id)
        .first()
    )
    if not sl:
        raise HTTPException(status_code=404, detail="Shopping list not found")
    db.delete(sl)
    db.commit()
