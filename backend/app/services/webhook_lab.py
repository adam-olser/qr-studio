"""
Reports metadata events to Webhook Lab (https://github.com/adam-olser/webhook-lab).

Fire and forget: a slow or dead Webhook Lab never delays or fails a QR request. The ingest URL
is a secret capability, so it is never logged and the events carry metadata only (no QR content).
"""

import asyncio
import logging
from typing import Any, Dict, Optional, Set

import httpx

from ..core.config import settings

logger = logging.getLogger(__name__)

# httpx logs every request URL at INFO, and the ingest URL contains the secret key.
logging.getLogger("httpx").setLevel(logging.WARNING)

_pending: Set["asyncio.Task[bool]"] = set()  # a task with no reference can be garbage collected


async def send_event(
    event_type: str,
    data: Dict[str, Any],
    transport: Optional[httpx.AsyncBaseTransport] = None,
) -> bool:
    """POST one event. Returns whether Webhook Lab accepted it; never raises."""
    url = settings.WEBHOOK_LAB_INGEST_URL
    if not url:
        return False
    try:
        async with httpx.AsyncClient(
            timeout=settings.WEBHOOK_LAB_TIMEOUT, transport=transport
        ) as client:
            response = await client.post(url, json={"type": event_type, **data})
        if response.status_code >= 300:
            logger.warning("webhook-lab rejected an event: status %s", response.status_code)
            return False
        return True
    except Exception as exc:  # the message can contain the URL: log the class only
        logger.warning("webhook-lab event failed: %s", type(exc).__name__)
        return False


def emit(event_type: str, data: Dict[str, Any]) -> None:
    """Schedule an event and return at once. Does nothing when disabled or outside a loop."""
    if not settings.WEBHOOK_LAB_INGEST_URL:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(send_event(event_type, data))
    _pending.add(task)
    task.add_done_callback(_pending.discard)
