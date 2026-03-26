"""Process incoming LMS webhook events (Neon PostgreSQL via psycopg2)."""
import json
import logging
from backend.services.db_service import db_cursor, save_quiz_attempt, award_xp

logger = logging.getLogger(__name__)


async def process_moodle_event(payload: dict) -> dict:
    event_type = payload.get("event", "unknown")
    with db_cursor() as (conn, cur):
        cur.execute("""
            INSERT INTO lms_events (source, event_type, payload)
            VALUES (%s, %s, %s)
        """, ("moodle", event_type, json.dumps(payload)))

    if event_type == "quiz_submitted":
        user_id = payload.get("edumorph_user_id", "")
        if user_id:
            save_quiz_attempt(
                user_id=user_id,
                quiz_id=payload.get("quiz_id", "moodle_quiz"),
                topic=payload.get("topic", "General"),
                score=int(payload.get("score_pct", 0)),
                total_questions=payload.get("total_questions", 0),
                incorrect_concepts=[], strong_areas=[], weak_areas=[]
            )
            award_xp(user_id, "quiz_completed")
    return {"event_type": event_type, "processed": True}


async def process_canvas_event(payload: dict) -> dict:
    event_type = payload.get("event_type", "unknown")
    with db_cursor() as (conn, cur):
        cur.execute("""
            INSERT INTO lms_events (source, event_type, payload)
            VALUES (%s, %s, %s)
        """, ("canvas", event_type, json.dumps(payload)))
    # Extend with Canvas-specific logic per event type
    return {"event_type": event_type, "processed": True}
