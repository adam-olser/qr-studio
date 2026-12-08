"""
The client's address, as seen by the proxy in front of us.

A proxy appends the address it received the connection from to X-Forwarded-For;
anything before that was written by the client and can be anything. So the
trusted entry is counted from the right, by the number of proxies we run
behind, never taken from the left.
"""

from fastapi import Request

from .config import settings


def client_address(request: Request) -> str:
    forwarded = [p.strip() for p in request.headers.get("X-Forwarded-For", "").split(",") if p.strip()]
    hops = settings.TRUSTED_PROXY_HOPS
    if forwarded and hops > 0:
        return forwarded[-min(hops, len(forwarded))]
    return request.client.host if request.client else "unknown"
