"""
Authentication utilities for the Distributed Log Aggregator.

Handles JWT tokens, API keys, and tenant resolution.
"""

import secrets
import time
from datetime import datetime, timedelta
from typing import Optional, Union

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext

from .config import get_settings
from .models import Tenant

# Security configuration
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)

# JWT configuration
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    settings = get_settings()
    
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.jwt_secret, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[dict]:
    """Verify and decode a JWT token."""
    settings = get_settings()
    
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def generate_api_key() -> str:
    """Generate a secure API key."""
    return f"sk-{secrets.token_urlsafe(32)}"


def verify_api_key(api_key: str) -> bool:
    """Verify if an API key is valid format."""
    if not api_key:
        return False
    
    # Check if it starts with sk- and has sufficient length
    if not api_key.startswith("sk-") or len(api_key) < 20:
        return False
    
    return True


async def get_current_tenant(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> str:
    """
    Extract tenant ID from JWT token or API key.
    
    Supports both JWT tokens and API keys in the Authorization header.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = credentials.credentials
    
    # Try JWT token first
    payload = verify_token(token)
    if payload and "tenant_id" in payload:
        return payload["tenant_id"]
    
    # Try API key
    if verify_api_key(token):
        # In a real implementation, you would look up the API key in the database
        # For now, we'll assume it's valid and extract tenant from the key format
        # This is a simplified approach - in production, you'd validate against stored keys
        
        # For demo purposes, assume the default tenant
        # In production, you'd have a database lookup here
        return "default"
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_tenant_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)
) -> Optional[str]:
    """
    Extract tenant ID from JWT token or API key, but don't require it.
    
    Returns None if no valid credentials are provided.
    """
    if not credentials:
        return None
    
    token = credentials.credentials
    
    # Try JWT token first
    payload = verify_token(token)
    if payload and "tenant_id" in payload:
        return payload["tenant_id"]
    
    # Try API key
    if verify_api_key(token):
        return "default"
    
    return None


def create_tenant_token(tenant_id: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT token for a specific tenant."""
    data = {"sub": tenant_id, "tenant_id": tenant_id, "type": "tenant"}
    return create_access_token(data, expires_delta)


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


class RateLimiter:
    """Simple rate limiter using Redis."""
    
    def __init__(self, redis_client, tenant_id: str, limit_per_minute: int, burst: int):
        self.redis = redis_client
        self.tenant_id = tenant_id
        self.limit_per_minute = limit_per_minute
        self.burst = burst
        self.key = f"rate_limit:{tenant_id}"
    
    async def is_allowed(self) -> bool:
        """Check if the request is allowed under rate limiting."""
        current_time = int(time.time())
        window_start = current_time - 60  # 1 minute window
        
        # Get current count for this window
        current_count = await self.redis.zcount(self.key, window_start, current_time)
        
        if current_count >= self.limit_per_minute:
            return False
        
        # Add current request to the window
        await self.redis.zadd(self.key, {str(current_time): current_time})
        
        # Set expiry to clean up old entries
        await self.redis.expire(self.key, 120)  # 2 minutes
        
        return True
    
    async def get_remaining(self) -> int:
        """Get remaining requests allowed in current window."""
        current_time = int(time.time())
        window_start = current_time - 60
        
        current_count = await self.redis.zcount(self.key, window_start, current_time)
        return max(0, self.limit_per_minute - current_count)
    
    async def get_reset_time(self) -> int:
        """Get the time when the rate limit resets."""
        current_time = int(time.time())
        return current_time + 60 - (current_time % 60)


def get_rate_limit_headers(rate_limiter: RateLimiter) -> dict:
    """Get rate limit headers for HTTP response."""
    return {
        "X-RateLimit-Limit": str(rate_limiter.limit_per_minute),
        "X-RateLimit-Remaining": str(rate_limiter.get_remaining()),
        "X-RateLimit-Reset": str(rate_limiter.get_reset_time()),
    }


class TenantContext:
    """Context manager for tenant operations."""
    
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id
        self._start_time = None
    
    def __enter__(self):
        self._start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._start_time:
            duration = time.time() - self._start_time
            # Log tenant operation duration if needed
            pass
    
    @property
    def stream_key(self) -> str:
        """Get Redis stream key for this tenant."""
        return f"logs:{self.tenant_id}:app"
    
    @property
    def index_name(self) -> str:
        """Get OpenSearch index name for this tenant."""
        from datetime import datetime
        current_date = datetime.utcnow()
        return f"logs-{current_date.strftime('%Y-%m')}"
    
    def get_retention_date(self) -> datetime:
        """Get the date before which logs should be deleted."""
        settings = get_settings()
        return datetime.utcnow() - timedelta(days=settings.retention_days)
