"""API dependencies for authentication, rate limiting, etc."""
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_api_key, limiter
from app.utils.logging import get_logger

logger = get_logger(__name__)


def get_database_session(db: Session = Depends(get_db)) -> Session:
    """Dependency to get database session."""
    return db


def get_api_key(x_api_key: str = Depends(verify_api_key)) -> str:
    """Dependency to verify API key."""
    return x_api_key


def get_rate_limiter(request: Request):
    """Dependency to get rate limiter."""
    return limiter
