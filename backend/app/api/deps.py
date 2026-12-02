import time
from collections import defaultdict
from typing import Dict, List, Optional
from pydantic import BaseModel
from fastapi import Header, Depends, HTTPException, status


class Principal(BaseModel):
    user_id: str = "anonymous"
    roles: list[str] = ["anonymous"]
    is_authenticated: bool = False


async def get_principal(
    authorization: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
) -> Principal:
    """Authentication-ready dependency defaulting to anonymous principal."""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.replace("Bearer ", "").strip()
        user = x_user_id or "authenticated_user"
        return Principal(user_id=user, roles=["user"], is_authenticated=bool(token))
    if x_user_id:
        return Principal(user_id=x_user_id, roles=["user"], is_authenticated=True)
    return Principal()


class RateLimiter:
    """Sliding-window rate limiter per client principal (§14)."""

    def __init__(self, requests_per_minute: int = 120):
        self.rpm = requests_per_minute
        self.requests: Dict[str, List[float]] = defaultdict(list)

    async def __call__(self, principal: Principal = Depends(get_principal)):
        now = time.time()
        client_key = principal.user_id
        # Keep timestamps within the last 60 seconds
        self.requests[client_key] = [t for t in self.requests[client_key] if now - t < 60.0]

        if len(self.requests[client_key]) >= self.rpm:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded: maximum {self.rpm} requests per minute.",
            )
        self.requests[client_key].append(now)
        return True


rate_limit_query = RateLimiter(requests_per_minute=120)
rate_limit_ingest = RateLimiter(requests_per_minute=30)
