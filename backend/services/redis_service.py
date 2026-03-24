"""
EduMorph+ — M₁ Short-Term Memory (Redis)
Caches recent conversation turns and high-frequency query embeddings.
"""
import json
import hashlib
import logging
from functools import lru_cache
import redis
from backend.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_redis():
    settings = get_settings()
    return redis.from_url(settings.redis_url, decode_responses=True)


def _session_key(session_id: str) -> str:
    return f"session:{session_id}:history"


def _embed_cache_key(text: str) -> str:
    return f"embed:{hashlib.md5(text.encode()).hexdigest()}"


# ── Session History (M₁ conversation context) ────────────────────────────────

def get_session_history(session_id: str) -> list[dict]:
    """Retrieve last N conversation turns from Redis."""
    try:
        r = get_redis()
        raw = r.get(_session_key(session_id))
        return json.loads(raw) if raw else []
    except Exception as e:
        logger.warning(f"Redis get_session_history failed: {e}")
        return []


def append_session_turn(session_id: str, role: str, content: str, ttl: int = None):
    """Append a chat turn to the session history in Redis."""
    try:
        r = get_redis()
        settings = get_settings()
        history = get_session_history(session_id)
        history.append({"role": role, "content": content})
        history = history[-12:]  # Keep last 6 turns (12 messages)
        r.setex(
            _session_key(session_id),
            ttl or settings.redis_session_ttl,
            json.dumps(history)
        )
    except Exception as e:
        logger.warning(f"Redis append_session_turn failed: {e}")


def clear_session(session_id: str):
    try:
        get_redis().delete(_session_key(session_id))
    except Exception:
        pass


# ── Embedding Cache (reduces SentenceTransformer calls) ──────────────────────

def get_cached_embedding(text: str) -> list[float] | None:
    try:
        raw = get_redis().get(_embed_cache_key(text))
        return json.loads(raw) if raw else None
    except Exception:
        return None


def cache_embedding(text: str, embedding: list[float], ttl: int = 86400):
    try:
        get_redis().setex(_embed_cache_key(text), ttl, json.dumps(embedding))
    except Exception:
        pass


def get_cache_stats() -> dict:
    """Return cache hit rate estimation from Redis INFO."""
    try:
        info = get_redis().info("stats")
        hits = info.get("keyspace_hits", 0)
        misses = info.get("keyspace_misses", 0)
        total = hits + misses
        hit_rate = round(hits / total * 100, 1) if total > 0 else 0.0
        return {"hits": hits, "misses": misses, "hit_rate_pct": hit_rate}
    except Exception as e:
        return {"error": str(e)}
