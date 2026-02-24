"""Security utilities for API authentication and rate limiting."""
from fastapi import Header, HTTPException, status
from typing import Optional

from app.core.config import settings
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded


# Initialize rate limiter
limiter = Limiter(key_func=get_remote_address)


def verify_api_key(x_api_key: Optional[str] = Header(None, alias="X-API-Key")) -> str:
    """
    Verify API key from header.
    
    In development mode (REQUIRE_API_KEY=False), this function will skip validation
    for convenience. In production, always set REQUIRE_API_KEY=True.
    
    Args:
        x_api_key: API key from X-API-Key header
        
    Returns:
        API key if valid (or "dev" in development mode)
        
    Raises:
        HTTPException: If API key is missing or invalid (only when REQUIRE_API_KEY=True)
    """
    # Skip API key validation in development mode
    if not settings.REQUIRE_API_KEY:
        return x_api_key or "dev"
    
    # Production mode: require and validate API key
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is required. Please provide X-API-Key header.",
        )
    
    # Strip whitespace from API key
    x_api_key = x_api_key.strip()
    
    if x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid API key. Expected: '{settings.API_KEY}', Got: '{x_api_key}'",
        )
    
    return x_api_key
