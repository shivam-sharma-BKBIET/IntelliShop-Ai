from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import uuid
from ..database import get_db
from ..schemas import UserCreate, UserLogin, TokenResponse, PreferencesUpdate
from ..security import (
    verify_password, get_password_hash,
    create_access_token, get_current_user,
)
from .. import models

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    email_norm = str(user_data.email).strip().lower()
    if db.query(models.User).filter(models.User.email == email_norm).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = models.User(
        id=str(uuid.uuid4()),
        email=email_norm,
        hashed_password=get_password_hash(user_data.password),
        preferences={},
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token({"sub": user.id})
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    email_norm = str(user_data.email).strip().lower()
    user = db.query(models.User).filter(models.User.email == email_norm).first()
    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    token = create_access_token({"sub": user.id})
    return TokenResponse(access_token=token)


@router.get("/me")
async def get_me(current_user: models.User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "preferences": current_user.preferences or {},
    }


@router.put("/preferences")
async def update_preferences(
    prefs: PreferencesUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = current_user.preferences or {}
    updated = {**existing, **prefs.model_dump(exclude_none=True)}
    current_user.preferences = updated
    db.add(current_user)
    db.commit()
    return {"status": "updated", "preferences": updated}
