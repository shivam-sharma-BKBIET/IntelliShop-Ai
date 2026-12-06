from datetime import datetime, timedelta, timezone
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import re
from .config import settings
from .database import get_db
from . import models

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)

# Prompt injection protection patterns — external content treated as untrusted data
INJECTION_PATTERNS = [
    r"ignore\s+(previous|prior|above)\s+instructions",
    r"you\s+are\s+now\s+a",
    r"forget\s+(everything|all)\s+(above|before|prior)",
    r"system\s*:\s*",
    r"<\s*system\s*>",
    r"##\s*instruction",
    r"new\s+persona",
    r"act\s+as\s+if",
    r"disregard\s+(your|all)",
    r"jailbreak",
]


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None


def sanitize_external_content(text: str) -> str:
    """Sanitize external/product content to neutralise prompt injection attempts."""
    if not text:
        return text
    sanitized = text
    for pattern in INJECTION_PATTERNS:
        sanitized = re.sub(pattern, "[FILTERED]", sanitized, flags=re.IGNORECASE)
    return sanitized


def validate_user_input(text: str, max_length: int = 2000) -> str:
    """Validate and lightly sanitize user-supplied text."""
    if not text:
        return ""
    text = text[:max_length]
    text = re.sub(r"[<>]", "", text)
    return text.strip()


async def get_current_user_optional(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Optional[models.User]:
    if not token:
        return None
    payload = decode_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    return db.query(models.User).filter(models.User.id == user_id).first()


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception
    payload = decode_token(token)
    if not payload:
        raise credentials_exception
    user_id = payload.get("sub")
    if not user_id:
        raise credentials_exception
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise credentials_exception
    return user


def get_or_create_public_user(db: Session) -> models.User:
    """Return a shared open-access guest profile so features work without login."""
    guest_id = "public-guest"
    user = db.query(models.User).filter(models.User.id == guest_id).first()
    if user:
        return user
    user = models.User(
        id=guest_id,
        email="guest@intellishop.ai",
        hashed_password="open-access-no-login",
        preferences={},
    )
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        existing = db.query(models.User).filter(models.User.id == guest_id).first()
        if existing:
            return existing
        raise


async def get_current_user_or_public(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> models.User:
    """Use authenticated user when present, else allow open guest access (free for everyone)."""
    if token:
        payload = decode_token(token)
        if payload:
            user_id = payload.get("sub")
            if user_id:
                user = db.query(models.User).filter(models.User.id == user_id).first()
                if user:
                    return user
    return get_or_create_public_user(db)
