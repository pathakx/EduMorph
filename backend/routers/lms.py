"""
EduMorph+ — LMS Integration Router
Receives webhooks from Moodle and Canvas to sync quiz results and enrollments.
"""
import logging
from fastapi import APIRouter, HTTPException, Request, Header
from backend.services import lms_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/lms", tags=["LMS"])


@router.post("/webhook/moodle")
async def moodle_webhook(request: Request, x_moodle_token: str = Header(default="")):
    """Receive Moodle event webhooks (quiz submitted, user enrolled, etc.)"""
    from backend.config import get_settings
    # Simple token auth for LMS webhook security
    if x_moodle_token != get_settings().lms_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook token")
    payload = await request.json()
    result = await lms_service.process_moodle_event(payload)
    return {"status": "processed", "result": result}


@router.post("/webhook/canvas")
async def canvas_webhook(request: Request, x_canvas_token: str = Header(default="")):
    """Receive Canvas LMS event webhooks."""
    from backend.config import get_settings
    if x_canvas_token != get_settings().lms_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook token")
    payload = await request.json()
    result = await lms_service.process_canvas_event(payload)
    return {"status": "processed", "result": result}


@router.get("/sync-status")
async def sync_status():
    """Return count of LMS events processed."""
    from backend.services.db_service import db_cursor
    with db_cursor() as (conn, cur):
        cur.execute("SELECT COUNT(*) FROM lms_events")
        total = cur.fetchone()[0]
    return {"total_lms_events": total}
