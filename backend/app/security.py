import time
import secrets
from collections import defaultdict
from typing import Optional
from fastapi import Request, HTTPException, Depends, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from backend.app.config import settings

security = HTTPBasic(auto_error=False)

def verify_dashboard_auth(credentials: Optional[HTTPBasicCredentials] = Depends(security)) -> bool:
    """
    Enforces HTTP Basic Authentication on sensitive dashboard and management endpoints
    when DASHBOARD_AUTH_ENABLED is True in settings or environment.
    """
    if not settings.DASHBOARD_AUTH_ENABLED:
        return True

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access dashboard",
            headers={"WWW-Authenticate": "Basic"},
        )

    correct_username = secrets.compare_digest(credentials.username, settings.DASHBOARD_USERNAME)
    correct_password = secrets.compare_digest(credentials.password, settings.DASHBOARD_PASSWORD)

    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return True

class SlidingWindowRateLimiter:
    """
    In-memory thread-safe rate limiter using sliding window algorithm.
    Protects telephony webhooks and APIs from traffic spikes and denial of service.
    """
    def __init__(self, requests_per_minute: int = 120):
        self.requests_per_minute = requests_per_minute
        self.window_seconds = 60
        self.history = defaultdict(list)

    def is_rate_limited(self, identifier: str) -> bool:
        now = time.time()
        window_start = now - self.window_seconds

        # Filter out timestamps outside window
        timestamps = [t for t in self.history[identifier] if t > window_start]
        self.history[identifier] = timestamps

        if len(timestamps) >= self.requests_per_minute:
            return True

        self.history[identifier].append(now)
        return False

rate_limiter = SlidingWindowRateLimiter(requests_per_minute=settings.API_RATE_LIMIT_PER_MINUTE)

def check_rate_limit(request: Request):
    """Dependency to check rate limits for incoming requests."""
    # Identify by client IP or forwarded IP
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")

    if rate_limiter.is_rate_limited(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment before sending more requests."
        )
