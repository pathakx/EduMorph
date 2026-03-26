"""
EduMorph+ - Database Service (Neon PostgreSQL via psycopg2)
All database read/write operations for Phase 3.
"""
import json
import logging
from contextlib import contextmanager
from backend.config import get_settings

logger = logging.getLogger(__name__)


# ── Connection helper ─────────────────────────────────────────────────────────

def get_db_conn():
    """Open a new psycopg2 connection to Neon. Always close after use."""
    import psycopg2
    s = get_settings()
    if not s.database_url:
        raise RuntimeError("DATABASE_URL must be set in .env")
    return psycopg2.connect(s.database_url)


@contextmanager
def db_cursor():
    """Context manager: yields (conn, cur), commits on success, rolls back on error."""
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def _row_to_dict(cur, rows):
    """Convert psycopg2 rows to list of dicts using cursor description."""
    cols = [desc[0] for desc in cur.description]
    return [dict(zip(cols, row)) for row in rows]


# ── Quiz Results ──────────────────────────────────────────────────────────────

def save_quiz_attempt(user_id: str, quiz_id: str, topic: str,
                      score: int, total_questions: int,
                      incorrect_concepts: list, strong_areas: list, weak_areas: list):
    with db_cursor() as (conn, cur):
        cur.execute("""
            INSERT INTO quiz_attempts
              (user_id, quiz_id, topic, score, total_questions,
               incorrect_concepts, strong_areas, weak_areas)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id, quiz_id, topic or "General", score, total_questions,
            incorrect_concepts, strong_areas, weak_areas
        ))
    _update_mastery(user_id, topic or "General", score)


def _update_mastery(user_id: str, topic: str, new_score: int):
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT mastery_score, attempts FROM concept_mastery
            WHERE user_id = %s AND topic = %s
        """, (user_id, topic))
        row = cur.fetchone()
        if row:
            old_mastery, attempts = row
            attempts += 1
            new_mastery = round((old_mastery * (attempts - 1) + new_score) / attempts, 1)
            cur.execute("""
                UPDATE concept_mastery
                SET mastery_score = %s, attempts = %s, last_updated = now()
                WHERE user_id = %s AND topic = %s
            """, (new_mastery, attempts, user_id, topic))
        else:
            cur.execute("""
                INSERT INTO concept_mastery (user_id, topic, mastery_score, attempts)
                VALUES (%s, %s, %s, 1)
            """, (user_id, topic, float(new_score)))


# ── Engagement Events ─────────────────────────────────────────────────────────

def log_event(user_id: str, event_type: str, metadata: dict = {}):
    """Fire-and-forget engagement event logging."""
    try:
        with db_cursor() as (conn, cur):
            cur.execute("""
                INSERT INTO engagement_events (user_id, event_type, metadata)
                VALUES (%s, %s, %s)
            """, (user_id, event_type, json.dumps(metadata)))
    except Exception as e:
        logger.warning(f"Event log failed (non-critical): {e}")


# ── Student Analytics ─────────────────────────────────────────────────────────

def get_user_mastery(user_id: str) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT topic, mastery_score, attempts, last_updated
            FROM concept_mastery WHERE user_id = %s
        """, (user_id,))
        return _row_to_dict(cur, cur.fetchall())


def get_user_quiz_history(user_id: str, limit: int = 20) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT quiz_id, topic, score, total_questions, taken_at
            FROM quiz_attempts
            WHERE user_id = %s
            ORDER BY taken_at DESC LIMIT %s
        """, (user_id, limit))
        return _row_to_dict(cur, cur.fetchall())


def get_exam_readiness(user_id: str) -> float:
    """Weighted average of last 5 quiz scores (most recent = highest weight)."""
    history = get_user_quiz_history(user_id, limit=5)
    if not history:
        return 0.0
    scores = [row["score"] for row in history]
    weights = list(range(len(scores), 0, -1))
    return round(sum(s * w for s, w in zip(scores, weights)) / sum(weights), 1)


# ── Teacher / Classroom Analytics ─────────────────────────────────────────────

def get_all_students() -> list:
    with db_cursor() as (conn, cur):
        cur.execute("SELECT id, name, role, created_at FROM users WHERE role = 'student'")
        return _row_to_dict(cur, cur.fetchall())


def get_class_heatmap_db() -> list:
    """Returns [{student_id, student_name, topic, score, status, attempts}]"""
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT u.id AS student_id, u.name AS student_name,
                   cm.topic, cm.mastery_score, cm.attempts
            FROM users u
            JOIN concept_mastery cm ON cm.user_id = u.id
            WHERE u.role = 'student'
            ORDER BY u.name, cm.topic
        """)
        rows = []
        for r in cur.fetchall():
            score = float(r[3])
            rows.append({
                "student_id": str(r[0]),
                "student_name": r[1],
                "topic": r[2],
                "score": round(score),
                "status": "green" if score >= 75 else "yellow" if score >= 50 else "red",
                "attempts": r[4]
            })
        return rows


def get_engagement_summary() -> list:
    """Returns per-student engagement counts."""
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT u.id, u.name,
              COUNT(*) FILTER (WHERE ee.event_type = 'chat_question')      AS chat_questions,
              COUNT(*) FILTER (WHERE ee.event_type = 'flashcard_viewed')   AS flashcards_viewed,
              COUNT(*) FILTER (WHERE ee.event_type = 'quiz_completed')     AS quizzes_taken,
              COUNT(ee.id)                                                  AS total_events
            FROM users u
            LEFT JOIN engagement_events ee ON ee.user_id = u.id
            WHERE u.role = 'student'
            GROUP BY u.id, u.name
            ORDER BY u.name
        """)
        result = []
        for r in cur.fetchall():
            total = r[5] or 0
            result.append({
                "student_id": str(r[0]), "student_name": r[1],
                "chat_questions": r[2] or 0, "flashcards_viewed": r[3] or 0,
                "quizzes_taken": r[4] or 0, "total_events": total,
                "activity_status": "inactive" if total == 0 else "struggling" if total < 5 else "active"
            })
        return result


def run_ai_diagnostic() -> list:
    """Aggregate quiz_attempts to detect failing clusters and insert teacher_alerts."""
    with db_cursor() as (conn, cur):
        cur.execute("SELECT topic, score FROM quiz_attempts")
        attempts = cur.fetchall()

    topic_scores: dict = {}
    for topic, score in attempts:
        topic_scores.setdefault(topic, []).append(score)

    alerts = []
    for topic, scores in topic_scores.items():
        failing = [s for s in scores if s < 60]
        pct = round(len(failing) / len(scores) * 100)
        if pct > 50:
            severity = "high" if pct > 70 else "medium"
            alert = {
                "topic": topic, "failing_pct": pct,
                "failing_count": len(failing),
                "total_students": len(scores),
                "severity": severity,
                "message": f"{pct}% of students scored below 60 on '{topic}'"
            }
            with db_cursor() as (conn, cur):
                cur.execute("""
                    INSERT INTO teacher_alerts
                      (topic, failing_pct, failing_count, total_students, severity, message)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (topic, pct, len(failing), len(scores), severity, alert["message"]))
            alerts.append(alert)
    return alerts


def get_peer_benchmarks(user_id: str) -> list:
    """Compare user's mastery scores against class averages."""
    user_mastery = {r["topic"]: r["mastery_score"] for r in get_user_mastery(user_id)}
    with db_cursor() as (conn, cur):
        cur.execute("SELECT topic, mastery_score FROM concept_mastery")
        all_rows = cur.fetchall()

    topic_class: dict = {}
    for topic, score in all_rows:
        topic_class.setdefault(topic, []).append(float(score))

    result = []
    for topic, scores in topic_class.items():
        class_avg = sum(scores) / len(scores)
        user_score = user_mastery.get(topic, 0)
        scores_sorted = sorted(scores, reverse=True)
        user_rank_pct = round((scores_sorted.index(
            min(scores_sorted, key=lambda x: abs(x - user_score))
        ) + 1) / len(scores_sorted) * 100)
        result.append({
            "topic": topic,
            "user_score": round(user_score),
            "class_avg": round(class_avg),
            "percentile": 100 - user_rank_pct,
            "diff": round(user_score - class_avg)
        })
    return result


# ── Local File Storage (Phase 4 — adapted from Supabase Storage) ──────────────

import os
import shutil
from pathlib import Path


def save_file_to_disk(file_bytes: bytes, filename: str, upload_dir: str) -> str:
    """Save uploaded file bytes to the local upload directory. Returns the full path."""
    dest_dir = Path(upload_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / filename
    with open(dest_path, "wb") as f:
        f.write(file_bytes)
    logger.info(f"File saved to disk: {dest_path}")
    return str(dest_path)


def get_file_from_disk(filename: str, upload_dir: str) -> bytes:
    """Read a previously saved file from the upload directory."""
    path = Path(upload_dir) / filename
    if not path.exists():
        raise FileNotFoundError(f"File not found: {filename}")
    return path.read_bytes()


def delete_file_from_disk(filename: str, upload_dir: str) -> bool:
    """Delete a file from the upload directory. Returns True if deleted."""
    path = Path(upload_dir) / filename
    if path.exists():
        path.unlink()
        logger.info(f"File deleted: {path}")
        return True
    return False

# ── XP and Level System ────────────────────────────────────────────────────

XP_REWARDS = {
    "quiz_completed": 20,
    "perfect_score": 50,
    "flashcard_viewed": 2,
    "chat_question": 5,
    "streak_bonus": 10,
    "first_upload": 30,
}

LEVEL_THRESHOLDS = [0, 100, 250, 500, 900, 1400, 2100, 3000, 4200, 6000, 10000]

def compute_level(xp: int) -> int:
    for lvl, threshold in enumerate(LEVEL_THRESHOLDS):
        if xp < threshold:
            return max(1, lvl)
    return len(LEVEL_THRESHOLDS)


def award_xp(user_id: str, action: str) -> dict:
    """Award XP for an action, update level, check streak, return summary."""
    from datetime import date

    xp_gain = XP_REWARDS.get(action, 0)
    if xp_gain == 0:
        return {}

    with db_cursor() as (conn, cur):
        cur.execute(
            "SELECT xp, level, streak_days, last_active FROM users WHERE id = %s",
            (user_id,)
        )
        row = cur.fetchone()
        if not row:
            return {}
        cols = [desc[0] for desc in cur.description]
        user = dict(zip(cols, row))

    new_xp = (user.get("xp") or 0) + xp_gain

    # Streak logic
    today = date.today()
    last = user.get("last_active")
    streak = user.get("streak_days") or 0
    if last:
        delta = (today - (last if isinstance(last, date) else date.fromisoformat(str(last)))).days
        streak = streak + 1 if delta == 1 else (0 if delta > 1 else streak)
        if delta == 1:
            new_xp += XP_REWARDS["streak_bonus"]
    else:
        streak = 1

    new_level = compute_level(new_xp)
    leveled_up = new_level > (user.get("level") or 1)

    with db_cursor() as (conn, cur):
        cur.execute("""
            UPDATE users SET xp = %s, level = %s, streak_days = %s, last_active = %s
            WHERE id = %s
        """, (new_xp, new_level, streak, today.isoformat(), user_id))

    # Check badge conditions
    _check_and_award_badges(user_id, action, new_xp, streak)

    return {"xp_gained": xp_gain, "new_xp": new_xp,
            "new_level": new_level, "leveled_up": leveled_up, "streak": streak}


def _check_and_award_badges(user_id: str, action: str, xp: int, streak: int):
    with db_cursor() as (conn, cur):
        cur.execute("SELECT badge_type FROM badges WHERE user_id = %s", (user_id,))
        existing = {row[0] for row in cur.fetchall()}

    to_award = []
    if action == "quiz_completed" and "first_quiz" not in existing:
        to_award.append("first_quiz")
    if action == "perfect_score" and "perfect_score" not in existing:
        to_award.append("perfect_score")
    if streak >= 7 and "streak_7" not in existing:
        to_award.append("streak_7")
    if streak >= 30 and "streak_30" not in existing:
        to_award.append("streak_30")
    if xp >= 1000 and "xp_1000" not in existing:
        to_award.append("xp_1000")

    for badge in to_award:
        with db_cursor() as (conn, cur):
            cur.execute(
                "INSERT INTO badges (user_id, badge_type) VALUES (%s, %s)",
                (user_id, badge)
            )


def get_leaderboard(limit: int = 10) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT id, name, xp, level,
                   RANK() OVER (ORDER BY xp DESC) AS rank
            FROM users WHERE role = 'student'
            LIMIT %s
        """, (limit,))
        return _row_to_dict(cur, cur.fetchall())


def get_user_badges(user_id: str) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("SELECT * FROM badges WHERE user_id = %s", (user_id,))
        return _row_to_dict(cur, cur.fetchall())


def get_user_xp_summary(user_id: str) -> dict:
    with db_cursor() as (conn, cur):
        cur.execute(
            "SELECT xp, level, streak_days FROM users WHERE id = %s",
            (user_id,)
        )
        row = cur.fetchone()
        if not row:
            return {"xp": 0, "level": 1, "streak_days": 0,
                    "next_level_xp": 100, "level_progress_pct": 0}
        cols = [desc[0] for desc in cur.description]
        user = dict(zip(cols, row))

    xp = user.get("xp") or 0
    level = user.get("level") or 1
    next_threshold = LEVEL_THRESHOLDS[min(level, len(LEVEL_THRESHOLDS)-1)]
    prev_threshold = LEVEL_THRESHOLDS[max(0, level-1)]
    progress = round((xp - prev_threshold) / max(1, next_threshold - prev_threshold) * 100)
    return {**user, "next_level_xp": next_threshold,
            "level_progress_pct": min(100, progress)}
