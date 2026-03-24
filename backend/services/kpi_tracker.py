"""
EduMorph+ — KPI Tracker
Tracks: latency, cache hit rate, hallucination flags.
Benchmarks: <1.2s latency | ~78% cache | <10% hallucination
"""
import threading
from collections import deque

_lock = threading.Lock()
_latencies: deque = deque(maxlen=1000)   # last 1000 queries
_cache_hits: int = 0
_cache_total: int = 0
_hallucination_flags: int = 0
_total_responses: int = 0


def record_query_latency(ms: float):
    with _lock:
        _latencies.append(ms)


def record_cache_hit(is_hit: bool = True):
    global _cache_hits, _cache_total
    with _lock:
        _cache_total += 1
        if is_hit:
            _cache_hits += 1


def record_hallucination_flag(flagged: bool):
    """Call with flagged=True when a response contains no source citations."""
    global _hallucination_flags, _total_responses
    with _lock:
        _total_responses += 1
        if flagged:
            _hallucination_flags += 1


def get_kpi_report() -> dict:
    with _lock:
        lats = list(_latencies)
        avg_latency = round(sum(lats) / len(lats), 1) if lats else 0
        p95_latency = round(sorted(lats)[int(len(lats) * 0.95)], 1) if lats else 0
        cache_rate = round(_cache_hits / _cache_total * 100, 1) if _cache_total else 0
        halluc_rate = round(_hallucination_flags / _total_responses * 100, 1) if _total_responses else 0

    return {
        "latency": {
            "avg_ms": avg_latency,
            "p95_ms": p95_latency,
            "target_ms": 1200,
            "status": "✅ On target" if avg_latency < 1200 else "⚠️ Above target"
        },
        "cache": {
            "hit_rate_pct": cache_rate,
            "total_queries": _cache_total,
            "target_pct": 78,
            "status": "✅ On target" if cache_rate >= 78 else "⚠️ Below target"
        },
        "hallucination": {
            "flagged_rate_pct": halluc_rate,
            "total_responses": _total_responses,
            "target_pct": 10,
            "status": "✅ On target" if halluc_rate <= 10 else "⚠️ Above target"
        }
    }
