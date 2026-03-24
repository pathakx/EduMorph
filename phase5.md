# Phase 5 — Research-Grade Architecture (Multi-Layer Memory + AI Intelligence Engine)

> **Goal:** Implement the full EduMorph+ architecture from the research paper — 3-tier memory (Redis M₁ + Qdrant M₂/M₃), Socratic tutoring, adaptive difficulty, real-time student clustering, and validated KPI benchmarks.
> **Prerequisite:** Phase 4 ✅ — JWT Auth and Supabase DB must be operational.

---

## 🏛️ Architecture Overview

```
Student Query (Q)
       │
       ▼
┌──────────────────────────────────────────────────────────┐
│               UNIFIED RAG PIPELINE                       │
│                                                          │
│  M₁: Redis       M₂: Qdrant (per-student)  M₃: Qdrant  │
│  (Session Cache) (Long-Term Error Memory)  (Curriculum) │
│       │                  │                      │        │
│       └──────────────────┴──────────────────────┘        │
│                          │                               │
│                   LLM (Groq API)                         │
│        R = LLM(Q, Retrieve(M₁), Retrieve(M₂), M₃)       │
└──────────────────────────────────────────────────────────┘
       │
       ▼
  Grounded Answer → Classroom Intelligence Engine
       │
       ▼
  Teacher Agent (Alerts, Clustering, Lesson Plans)
```

---

## 🗂️ Files to Create / Modify

### New Files
| Path | Description |
|---|---|
| `backend/services/redis_service.py` | M₁ — Redis session cache |
| `backend/services/qdrant_service.py` | M₂ + M₃ — Qdrant vector store (replaces ChromaDB) |
| `backend/services/memory_rag.py` | Unified 3-tier RAG pipeline orchestrator |
| `backend/services/socratic_service.py` | Socratic tutor prompt engine |
| `backend/services/adaptive_quiz.py` | M₂-driven adaptive difficulty engine |
| `backend/services/clustering_service.py` | Student clustering algorithm |
| `backend/services/kpi_tracker.py` | Response latency, cache hit, hallucination metrics |
| `backend/routers/intelligence.py` | New endpoints for clustering, lesson plans, KPIs |
| `frontend/src/components/KPIDashboard.jsx` | Live KPI metrics display |
| `frontend/src/components/LiveHeatmap.jsx` | Real-time SSE-fed classroom comprehension heatmap |
| `frontend/src/components/LessonPlanModal.jsx` | AI lesson plan generator modal |

### Modified Files
| Path | What Changes |
|---|---|
| `backend/routers/qa.py` | Use `memory_rag.py` instead of direct vector_store calls |
| `backend/routers/quiz.py` | Use `adaptive_quiz.py` for difficulty |
| `backend/services/llm_service.py` | Add Socratic prompt mode |
| `backend/main.py` | Register intelligence router, add SSE event endpoint |
| `backend/config.py` | Add Redis URL, Qdrant URL, KPI settings |
| `.env` | Add `REDIS_URL`, `QDRANT_URL`, `QDRANT_API_KEY` |
| `requirements.txt` | Add `redis`, `qdrant-client` |

---

## 📦 Step 1 — Install Dependencies & Infrastructure

### 1a — Python packages

```powershell
pip install redis qdrant-client
```

Add to `requirements.txt`:
```
redis==5.0.3
qdrant-client==1.9.1
```

### 1b — Run Redis locally (Docker)

```powershell
docker run -d --name edumorph-redis -p 6379:6379 redis:alpine
```

Or use [Redis Cloud free tier](https://redis.com/try-free/) — paste the connection URL into `.env`.

### 1c — Set up Qdrant (Docker)

```powershell
docker run -d --name edumorph-qdrant -p 6333:6333 -p 6334:6334 qdrant/qdrant
```

Or use [Qdrant Cloud free tier](https://cloud.qdrant.io/) — paste the URL + API key into `.env`.

### 1d — Add to `.env`

```env
REDIS_URL=redis://localhost:6379
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=          # Leave blank for local; set for Qdrant Cloud
QDRANT_CURRICULUM_COLLECTION=edumorph_curriculum
QDRANT_MEMORY_COLLECTION=edumorph_student_memory
```

### 1e — Update `backend/config.py`

```python
# Add inside class Settings:
redis_url: str = Field(default="redis://localhost:6379", env="REDIS_URL")
qdrant_url: str = Field(default="http://localhost:6333", env="QDRANT_URL")
qdrant_api_key: str = Field(default="", env="QDRANT_API_KEY")
qdrant_curriculum_collection: str = Field(default="edumorph_curriculum", env="QDRANT_CURRICULUM_COLLECTION")
qdrant_memory_collection: str = Field(default="edumorph_student_memory", env="QDRANT_MEMORY_COLLECTION")
redis_session_ttl: int = Field(default=3600, env="REDIS_SESSION_TTL")  # 1 hour
```

---

## 🔧 Step 2 — M₁: Redis Session Cache (`redis_service.py`)

```python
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
```

---

## 🔧 Step 3 — M₂/M₃: Qdrant Vector Store (`qdrant_service.py`)

```python
"""
EduMorph+ — M₂ + M₃ Vector Memory (Qdrant)
M₃: Curriculum Knowledge Base (replaces ChromaDB)
M₂: Per-student error/interaction long-term memory
"""
import logging
from functools import lru_cache
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter,
    FieldCondition, MatchValue, SearchRequest
)
from backend.config import get_settings
from backend.services.embedder import get_embedder

logger = logging.getLogger(__name__)
VECTOR_SIZE = 384  # all-MiniLM-L6-v2 output size


@lru_cache(maxsize=1)
def get_qdrant() -> QdrantClient:
    s = get_settings()
    if s.qdrant_api_key:
        return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)
    return QdrantClient(url=s.qdrant_url)


def ensure_collections():
    """Create M₂ and M₃ collections if they don't exist."""
    client = get_qdrant()
    s = get_settings()
    for name in [s.qdrant_curriculum_collection, s.qdrant_memory_collection]:
        existing = [c.name for c in client.get_collections().collections]
        if name not in existing:
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            logger.info(f"Created Qdrant collection: {name}")


# ── M₃: Curriculum Knowledge Base ────────────────────────────────────────────

def add_curriculum_chunks(chunks: list[dict]):
    """
    Add document chunks to M₃ (curriculum collection).
    Each chunk: {"id": str, "text": str, "document_id": str, "filename": str}
    """
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    texts = [c["text"] for c in chunks]
    embeddings = embedder.embed_texts(texts)

    points = [
        PointStruct(
            id=abs(hash(c["id"])) % (2**63),
            vector=emb.tolist(),
            payload={"text": c["text"], "document_id": c["document_id"],
                     "filename": c["filename"], "chunk_id": c["id"]}
        )
        for c, emb in zip(chunks, embeddings)
    ]
    client.upsert(collection_name=s.qdrant_curriculum_collection, points=points)


def query_curriculum(query_text: str, n_results: int = 5,
                     document_ids: list[str] = None) -> list[dict]:
    """Query M₃ with optional document_id filtering."""
    from backend.services.redis_service import get_cached_embedding, cache_embedding
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    # Check Redis embedding cache (M₁ assists M₃ query)
    cached = get_cached_embedding(query_text)
    if cached:
        query_vector = cached
    else:
        query_vector = embedder.embed_texts([query_text])[0].tolist()
        cache_embedding(query_text, query_vector)

    query_filter = None
    if document_ids:
        query_filter = Filter(must=[
            FieldCondition(key="document_id", match=MatchValue(any=document_ids))
        ])

    results = client.search(
        collection_name=s.qdrant_curriculum_collection,
        query_vector=query_vector,
        query_filter=query_filter,
        limit=n_results,
        with_payload=True
    )
    return [{"text": r.payload["text"], "filename": r.payload.get("filename",""),
             "score": r.score, "chunk_id": r.payload.get("chunk_id","")} for r in results]


# ── M₂: Student Long-Term Memory ──────────────────────────────────────────────

def store_student_error(user_id: str, concept: str, question: str, wrong_answer: str):
    """Embed and store a student's wrong answer in M₂ for future personalization."""
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    text = f"Error: {concept}\nQuestion: {question}\nWrong answer: {wrong_answer}"
    embedding = embedder.embed_texts([text])[0].tolist()

    import uuid, datetime
    client.upsert(
        collection_name=s.qdrant_memory_collection,
        points=[PointStruct(
            id=abs(hash(f"{user_id}:{concept}:{question}")) % (2**63),
            vector=embedding,
            payload={"user_id": user_id, "concept": concept, "question": question,
                     "wrong_answer": wrong_answer,
                     "recorded_at": datetime.datetime.utcnow().isoformat()}
        )]
    )


def get_student_weak_areas(user_id: str, query_text: str, n: int = 3) -> list[dict]:
    """Retrieve M₂ memories relevant to a query — used by Socratic tutor."""
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    query_vector = embedder.embed_texts([query_text])[0].tolist()
    results = client.search(
        collection_name=s.qdrant_memory_collection,
        query_vector=query_vector,
        query_filter=Filter(must=[
            FieldCondition(key="user_id", match=MatchValue(value=user_id))
        ]),
        limit=n, with_payload=True
    )
    return [{"concept": r.payload["concept"], "wrong_answer": r.payload["wrong_answer"],
             "score": r.score} for r in results]
```

---

## 🔧 Step 4 — Unified 3-Tier RAG Pipeline (`memory_rag.py`)

```python
"""
EduMorph+ — Unified Memory RAG
R = LLM(Q, Retrieve(M₁), Retrieve(M₂), Retrieve(M₃))
"""
import logging
import time
from backend.services import redis_service, qdrant_service
from backend.services.llm_service import get_llm_service
from backend.services.kpi_tracker import record_query_latency, record_cache_hit

logger = logging.getLogger(__name__)


async def unified_ask(
    question: str,
    session_id: str,
    user_id: str,
    document_ids: list[str] = None,
    mode: str = "chat",  # chat | socratic | quick_revision | deep_dive
    n_curriculum: int = 5
) -> dict:
    t_start = time.time()

    # ── M₁: Get session history from Redis ───────────────────────────────────
    session_history = redis_service.get_session_history(session_id)

    # ── M₂: Get student's past errors relevant to this question ─────────────
    past_errors = []
    if user_id:
        past_errors = qdrant_service.get_student_weak_areas(user_id, question, n=3)

    # ── M₃: Query curriculum knowledge base (Qdrant) ─────────────────────────
    cached_embed = redis_service.get_cached_embedding(question)
    if cached_embed:
        record_cache_hit()          # M₁ served the embedding — count as cache hit
    curriculum_chunks = qdrant_service.query_curriculum(question, n_curriculum, document_ids)

    # ── Build unified context ─────────────────────────────────────────────────
    curriculum_ctx = "\n\n---\n\n".join(
        f"[{c['filename']}] {c['text']}" for c in curriculum_chunks
    ) or "No curriculum content found."

    error_ctx = ""
    if past_errors:
        error_ctx = "\n\nStudent's past errors on related concepts:\n" + "\n".join(
            f"- Concept: {e['concept']} | Wrong answer: {e['wrong_answer']}"
            for e in past_errors
        )

    # ── Choose system prompt based on mode ────────────────────────────────────
    if mode == "socratic":
        system_prompt = f"""You are a Socratic tutor. Do NOT give the answer directly.
Instead, ask guiding questions that lead the student toward the answer themselves.
Reference their past errors below to tailor your questions.
Curriculum context (the ONLY factual source):
{curriculum_ctx}
{error_ctx}
Ask 2-3 guiding questions. End with a hint if needed."""
    elif mode == "deep_dive":
        system_prompt = f"""You are a deep-learning tutor. Give a thorough, detailed explanation with:
- Core concept breakdown
- Step-by-step reasoning
- Real-life examples
- Common misconceptions to avoid
Only use information from the curriculum context:
{curriculum_ctx}"""
    elif mode == "quick_revision":
        system_prompt = f"""You are a revision assistant. Give a concise bullet-point summary.
Max 5 bullets. Only from curriculum context:
{curriculum_ctx}"""
    else:  # chat (default)
        system_prompt = f"""Answer from the curriculum context only. Cite sources as [Doc N, Pg M].
Curriculum:
{curriculum_ctx}
{error_ctx}"""

    # ── Call LLM with M₁ (history) + M₂ (errors) + M₃ (curriculum) ──────────
    llm = get_llm_service()
    messages = [
        {"role": "system", "content": system_prompt},
        *session_history[-6:],
        {"role": "user", "content": question}
    ]
    response = llm.client.chat.completions.create(
        model=llm.settings.llm_model,
        messages=messages,
        temperature=0.2 if mode != "socratic" else 0.5,
        max_tokens=1024
    )
    answer = response.choices[0].message.content.strip()

    # ── Update M₁: append this turn to session history ───────────────────────
    redis_service.append_session_turn(session_id, "user", question)
    redis_service.append_session_turn(session_id, "assistant", answer)

    latency_ms = (time.time() - t_start) * 1000
    record_query_latency(latency_ms)
    logger.info(f"Unified RAG: {latency_ms:.0f}ms | mode={mode} | chunks={len(curriculum_chunks)}")

    return {
        "answer": answer,
        "sources": [{"filename": c["filename"], "score": c["score"]} for c in curriculum_chunks],
        "past_errors_used": len(past_errors),
        "mode": mode,
        "latency_ms": round(latency_ms, 1)
    }
```

---

## 🔧 Step 5 — KPI Tracker (`kpi_tracker.py`)

```python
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
```

---

## 🔧 Step 6 — Adaptive Quiz Difficulty (`adaptive_quiz.py`)

```python
"""
EduMorph+ — M₂-Driven Adaptive Quiz
Adjusts question difficulty based on student's Qdrant M₂ memory profile.
"""
from backend.services.db_service import get_user_mastery
from backend.services.llm_service import get_llm_service
import json, re, logging

logger = logging.getLogger(__name__)


def compute_adaptive_difficulty(user_id: str, topic: str) -> str:
    """
    Returns 'easy' | 'medium' | 'hard' based on M₂ mastery score.
    - <40%  mastery → easy (build confidence)
    - 40-74% mastery → medium
    - ≥75%  mastery → hard (stretch goal)
    """
    mastery = get_user_mastery(user_id)
    topic_mastery = next((m for m in mastery if m["topic"].lower() == topic.lower()), None)
    if not topic_mastery:
        return "medium"   # No data: default to medium
    score = topic_mastery["mastery_score"]
    if score < 40:
        return "easy"
    elif score < 75:
        return "medium"
    return "hard"


async def generate_adaptive_quiz(user_id: str, topic: str,
                                  num_questions: int, document_ids: list[str]) -> dict:
    """Generate quiz with difficulty auto-selected from student's M₂ profile."""
    from backend.services.qdrant_service import query_curriculum
    difficulty = compute_adaptive_difficulty(user_id, topic)
    mastery_context = f"Target difficulty: {difficulty.upper()} (auto-selected from student profile)"

    chunks = query_curriculum(topic, n_results=6, document_ids=document_ids)
    context = "\n\n".join(c["text"] for c in chunks)

    prompt = f"""Generate {num_questions} quiz questions about '{topic}'.
{mastery_context}
Context (use ONLY this):
{context}

Return a JSON array:
[{{"id":1,"question":"...","options":["A","B","C","D"],"correct_answer":"A","explanation":"...","difficulty":"{difficulty}"}}]
Output only the JSON array."""

    llm = get_llm_service()
    resp = llm.client.chat.completions.create(
        model=llm.settings.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3, max_tokens=2048
    )
    raw = resp.choices[0].message.content.strip()
    match = re.search(r"\[[\s\S]*\]", raw)
    questions = json.loads(match.group(0)) if match else []
    return {"questions": questions, "difficulty": difficulty, "topic": topic,
            "auto_difficulty": True, "mastery_context": mastery_context}
```

---

## 🔧 Step 7 — Student Clustering (`clustering_service.py`)

```python
"""
EduMorph+ — Student Clustering Algorithm (Classroom Intelligence Engine)
Groups students by quiz performance to identify failing clusters.
"""
import logging
from backend.services.db_service import get_supabase

logger = logging.getLogger(__name__)


def cluster_students_by_topic(topic: str) -> dict:
    """
    Partition students into 3 clusters for a given topic:
    - mastered (≥75%), developing (40-74%), struggling (<40%)
    """
    db = get_supabase()
    rows = db.table("quiz_attempts") \
        .select("user_id, score") \
        .eq("topic", topic).execute().data

    if not rows:
        return {"topic": topic, "clusters": {}, "total_students": 0}

    # Aggregate per-student average
    student_scores: dict = {}
    for row in rows:
        uid = row["user_id"]
        student_scores.setdefault(uid, []).append(row["score"])

    clusters = {"mastered": [], "developing": [], "struggling": []}
    for uid, scores in student_scores.items():
        avg = sum(scores) / len(scores)
        if avg >= 75:
            clusters["mastered"].append(uid)
        elif avg >= 40:
            clusters["developing"].append(uid)
        else:
            clusters["struggling"].append(uid)

    return {
        "topic": topic,
        "clusters": clusters,
        "total_students": len(student_scores),
        "struggling_count": len(clusters["struggling"]),
        "struggling_pct": round(len(clusters["struggling"]) / len(student_scores) * 100)
    }


def cluster_all_topics() -> list[dict]:
    """Run clustering across all topics with quiz data."""
    db = get_supabase()
    topics = db.table("quiz_attempts").select("topic").execute().data
    unique_topics = list({row["topic"] for row in topics})
    return [cluster_students_by_topic(t) for t in unique_topics]


async def generate_lesson_plan(topic: str, cluster_info: dict) -> str:
    """Generate a targeted lesson plan for the struggling cluster."""
    from backend.services.llm_service import get_llm_service
    from backend.services.qdrant_service import query_curriculum

    struggling_pct = cluster_info.get("struggling_pct", 0)
    struggling_count = cluster_info.get("struggling_count", 0)
    chunks = query_curriculum(topic, n_results=5)
    context = "\n\n".join(c["text"] for c in chunks)

    prompt = f"""You are an expert educator. {struggling_count} students ({struggling_pct}%) are struggling with '{topic}'.

Curriculum reference:
{context}

Write a structured 45-minute lesson plan in Markdown for a teacher to deliver to these students.
Include: Learning objectives, Warm-up (5 min), Direct instruction (15 min), Guided practice (15 min), Independent activity (10 min), Exit ticket."""

    llm = get_llm_service()
    resp = llm.client.chat.completions.create(
        model=llm.settings.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4, max_tokens=2048
    )
    return resp.choices[0].message.content.strip()
```

---

## 🔧 Step 8 — Intelligence Router (`backend/routers/intelligence.py`)

```python
"""EduMorph+ — Intelligence Router (Phase 5)"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.services import clustering_service, kpi_tracker
from backend.services.redis_service import get_cache_stats

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


class LessonPlanRequest(BaseModel):
    topic: str


class StudentErrorRequest(BaseModel):
    user_id: str
    concept: str
    question: str
    wrong_answer: str


@router.get("/clusters")
async def get_all_clusters():
    try:
        return {"clusters": clustering_service.cluster_all_topics()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/clusters/{topic}")
async def get_cluster(topic: str):
    try:
        return clustering_service.cluster_students_by_topic(topic)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/lesson-plan")
async def generate_lesson_plan(request: LessonPlanRequest):
    try:
        cluster = clustering_service.cluster_students_by_topic(request.topic)
        plan = await clustering_service.generate_lesson_plan(request.topic, cluster)
        return {"topic": request.topic, "cluster_info": cluster, "lesson_plan_markdown": plan}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/kpi")
async def get_kpi():
    try:
        report = kpi_tracker.get_kpi_report()
        cache_redis = get_cache_stats()
        report["cache"]["redis_stats"] = cache_redis
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/store-error")
async def store_student_error(request: StudentErrorRequest):
    """Store a student's wrong answer into M₂ (Qdrant long-term memory)."""
    try:
        from backend.services.qdrant_service import store_student_error
        store_student_error(
            request.user_id, request.concept,
            request.question, request.wrong_answer
        )
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

---

## 🔧 Step 9 — Update `backend/main.py`

```python
# Add to imports:
from backend.routers import documents, qa, quiz, flashcards, teacher, analytics, auth, intelligence  # ← add intelligence
from backend.services.qdrant_service import ensure_collections

# In the lifespan startup (inside `async with lifespan(app):`), add:
ensure_collections()  # Create Qdrant M₂/M₃ collections on startup

# Add router:
app.include_router(intelligence.router)
```

---

## 🔧 Step 10 — Update `/ask` to use Unified RAG Pipeline

Replace the body of `ask_question` in `backend/routers/qa.py`:

```python
from backend.services.memory_rag import unified_ask

@router.post("/ask")
async def ask_question(request: Request, body: QuestionRequest):
    """Now uses 3-tier unified RAG: M₁ Redis + M₂ Qdrant + M₃ Qdrant"""
    import time
    t = time.time()
    session_id = request.headers.get("X-Session-Id", "default")
    user_id = request.headers.get("X-User-Id", "")

    result = await unified_ask(
        question=body.question,
        session_id=session_id,
        user_id=user_id,
        document_ids=getattr(body, "document_ids", None),
        mode=getattr(body, "mode", "chat")
    )

    # Flag potential hallucination (no source citations in answer)
    from backend.services.kpi_tracker import record_hallucination_flag
    record_hallucination_flag("[" not in result["answer"])

    return result
```

---

## 🔧 Step 11 — Update `/quiz/generate` to use Adaptive Difficulty

```python
# In backend/routers/quiz.py, inside generate_quiz():

@router.post("/generate")
async def generate_quiz(request: Request, body: QuizGenerateRequest):
    user_id = request.headers.get("X-User-Id", "")
    if user_id and body.topic:
        # Use M₂-driven adaptive difficulty
        from backend.services.adaptive_quiz import generate_adaptive_quiz
        result = await generate_adaptive_quiz(
            user_id=user_id,
            topic=body.topic,
            num_questions=body.num_questions,
            document_ids=getattr(body, "document_ids", [])
        )
        return result
    # Fall back to existing logic if no user_id
    ...  # existing code
```

---

## 🔧 Step 12 — Store M₂ Errors After Quiz Evaluation

In `backend/routers/quiz.py`, at the end of `evaluate_quiz()`, add M₂ storage:

```python
# After saving to Supabase (Phase 3 code), add M₂ error storage:
try:
    user_id = request.headers.get("X-User-Id", "")
    if user_id:
        from backend.services.qdrant_service import store_student_error
        for evaluation in eval_data.get("evaluations", []):
            if not evaluation.get("is_correct", True):
                for concept in evaluation.get("missing_concepts", []):
                    store_student_error(
                        user_id=user_id,
                        concept=concept,
                        question=evaluation.get("question", ""),
                        wrong_answer=evaluation.get("student_answer", "")
                    )
except Exception as m2_err:
    logger.warning(f"M₂ storage skipped: {m2_err}")
```

---

## 🔧 Step 13 — Frontend: `KPIDashboard.jsx`

```jsx
import { useState, useEffect } from 'react';

const METRIC_COLORS = {
    '✅ On target': 'text-green-600 bg-green-50 border-green-200',
    '⚠️ Above target': 'text-red-600 bg-red-50 border-red-200',
    '⚠️ Below target': 'text-yellow-600 bg-yellow-50 border-yellow-200',
};

export default function KPIDashboard() {
    const [kpi, setKpi] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch('/api/intelligence/kpi')
            .then(r => r.json())
            .then(setKpi)
            .catch(console.error)
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div className="animate-pulse text-gray-400 text-sm">Loading KPI…</div>;
    if (!kpi) return null;

    const metrics = [
        {
            label: 'Avg Response Latency',
            value: `${kpi.latency.avg_ms} ms`,
            target: `Target: < ${kpi.latency.target_ms} ms`,
            sub: `P95: ${kpi.latency.p95_ms} ms`,
            status: kpi.latency.status,
        },
        {
            label: 'Cache Hit Rate (M₁)',
            value: `${kpi.cache.hit_rate_pct}%`,
            target: `Target: ≥ ${kpi.cache.target_pct}%`,
            sub: `${kpi.cache.total_queries} queries`,
            status: kpi.cache.status,
        },
        {
            label: 'Hallucination Flag Rate',
            value: `${kpi.hallucination.flagged_rate_pct}%`,
            target: `Target: ≤ ${kpi.hallucination.target_pct}%`,
            sub: `${kpi.hallucination.total_responses} responses`,
            status: kpi.hallucination.status,
        },
    ];

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📐 System KPIs (Research Paper Benchmarks)</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {metrics.map((m, i) => (
                    <div key={i} className={`rounded-xl border p-4 ${METRIC_COLORS[m.status] || ''}`}>
                        <p className="text-xs font-semibold opacity-70 mb-1">{m.label}</p>
                        <p className="text-2xl font-black mb-0.5">{m.value}</p>
                        <p className="text-xs opacity-60">{m.target}</p>
                        <p className="text-xs opacity-50 mt-1">{m.sub}</p>
                        <p className="text-xs font-bold mt-2">{m.status}</p>
                    </div>
                ))}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 14 — Frontend: `LessonPlanModal.jsx`

```jsx
import { useState } from 'react';
import { X, Download } from 'lucide-react';
import ReactMarkdown from 'react-markdown';

export default function LessonPlanModal({ topic, clusterInfo, onClose }) {
    const [plan, setPlan] = useState('');
    const [loading, setLoading] = useState(false);

    const generate = async () => {
        setLoading(true);
        try {
            const res = await fetch('/api/intelligence/lesson-plan', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ topic }),
            });
            const data = await res.json();
            setPlan(data.lesson_plan_markdown || '');
        } catch (e) {
            setPlan('Error generating plan. Please try again.');
        } finally {
            setLoading(false);
        }
    };

    const download = () => {
        const blob = new Blob([plan], { type: 'text/markdown' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `lesson_plan_${topic.replace(/\s+/g,'_')}.md`;
        a.click();
    };

    return (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl shadow-2xl w-full max-w-2xl max-h-[88vh] flex flex-col">
                <div className="flex items-center justify-between px-6 py-4 border-b">
                    <div>
                        <h2 className="font-bold text-gray-900">📋 Lesson Plan</h2>
                        <p className="text-sm text-gray-500">
                            Topic: <span className="font-semibold text-purple-600">{topic}</span>
                            {clusterInfo && ` · ${clusterInfo.struggling_count} struggling students`}
                        </p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg"><X size={18} /></button>
                </div>

                <div className="flex-1 overflow-y-auto px-6 py-4">
                    {!plan && !loading && (
                        <div className="text-center py-10">
                            <p className="text-gray-400 mb-6 text-sm">AI will generate a 45-minute lesson plan for the struggling cluster.</p>
                            <button onClick={generate}
                                className="px-6 py-3 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-xl font-bold hover:opacity-90">
                                Generate Lesson Plan
                            </button>
                        </div>
                    )}
                    {loading && (
                        <div className="flex flex-col items-center py-12">
                            <div className="w-10 h-10 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-3" />
                            <p className="text-gray-400 text-sm animate-pulse">Designing lesson plan…</p>
                        </div>
                    )}
                    {plan && <div className="prose prose-sm max-w-none"><ReactMarkdown>{plan}</ReactMarkdown></div>}
                </div>

                {plan && (
                    <div className="flex justify-end px-6 py-4 border-t bg-gray-50 rounded-b-2xl">
                        <button onClick={download}
                            className="flex items-center space-x-2 px-4 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-100">
                            <Download size={15} /> <span>Download .md</span>
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 15 — Migrate Existing Documents from ChromaDB → Qdrant

Run this **one-time migration script** from the project root:

```python
# Save as: scripts/migrate_chromadb_to_qdrant.py
"""One-time migration: ChromaDB M₃ → Qdrant M₃"""
import sys, os
sys.path.insert(0, os.path.abspath("."))

from backend.services.vector_store import get_vector_store
from backend.services.qdrant_service import add_curriculum_chunks, ensure_collections

def migrate():
    ensure_collections()
    vs = get_vector_store()
    # Get all documents from ChromaDB
    result = vs.collection.get(include=["documents", "metadatas"])
    docs = result.get("documents", [])
    metas = result.get("metadatas", [])
    ids = result.get("ids", [])

    chunks = [
        {
            "id": ids[i],
            "text": docs[i],
            "document_id": metas[i].get("document_id", ""),
            "filename": metas[i].get("filename", "unknown")
        }
        for i in range(len(docs))
    ]
    print(f"Migrating {len(chunks)} chunks from ChromaDB → Qdrant...")
    if chunks:
        add_curriculum_chunks(chunks)
    print("Migration complete ✅")

if __name__ == "__main__":
    migrate()
```

```powershell
# Run from project root (venv active):
python scripts/migrate_chromadb_to_qdrant.py
```

---

## ✅ Step 16 — Verification & KPI Measurement

### 16a — Backend health checks

```powershell
# Restart backend
python -m uvicorn backend.main:app --reload --port 8000

# Check collections exist in Qdrant
curl http://localhost:6333/collections

# Check Redis is connected
curl http://localhost:8000/intelligence/kpi

# Test clustering
curl http://localhost:8000/intelligence/clusters

# Test lesson plan generation
curl -X POST http://localhost:8000/intelligence/lesson-plan ^
  -H "Content-Type: application/json" ^
  -d "{\"topic\":\"Kinetic Friction\"}"
```

### 16b — Test Unified RAG (M₁+M₂+M₃)

```powershell
# First call (M₁ cache miss → M₃ Qdrant lookup)
curl -X POST http://localhost:8000/ask ^
  -H "Content-Type: application/json" ^
  -H "X-Session-Id: session123" ^
  -H "X-User-Id: <paste-student-uuid>" ^
  -d "{\"question\":\"Explain Newton's First Law\",\"mode\":\"chat\"}"

# Second call (M₁ cache hit for embedding)
# Repeat the same call — latency_ms should drop noticeably
```

### 16c — Test Socratic Mode

```powershell
curl -X POST http://localhost:8000/ask ^
  -H "Content-Type: application/json" ^
  -H "X-Session-Id: session123" ^
  -d "{\"question\":\"How does friction work?\",\"mode\":\"socratic\"}"
# Expect: guiding questions, NOT a direct answer
```

### 16d — KPI benchmarks to validate

After running ~50 queries:

| KPI | Target | Check at |
|---|---|---|
| `avg_ms` | < 1200 ms | `GET /intelligence/kpi` |
| `hit_rate_pct` | ≥ 78% | After repeated similar queries |
| `flagged_rate_pct` | ≤ 10% | After mixed grounded/ungrounded questions |

---

## 📁 Final File Structure After Phase 5

```
backend/
├── routers/
│   └── intelligence.py            ← NEW
├── services/
│   ├── redis_service.py           ← NEW (M₁)
│   ├── qdrant_service.py          ← NEW (M₂+M₃)
│   ├── memory_rag.py              ← NEW (Unified pipeline)
│   ├── adaptive_quiz.py           ← NEW
│   ├── clustering_service.py      ← NEW
│   └── kpi_tracker.py             ← NEW
├── routers/
│   ├── qa.py                      ← MODIFIED (use memory_rag)
│   └── quiz.py                    ← MODIFIED (adaptive difficulty + M₂ errors)
├── config.py                      ← MODIFIED
└── main.py                        ← MODIFIED

scripts/
└── migrate_chromadb_to_qdrant.py  ← NEW (one-time run)

frontend/src/components/
├── KPIDashboard.jsx               ← NEW
└── LessonPlanModal.jsx            ← NEW
```

---

## ⚡ Quick-Start Order

```
1.  docker run redis + qdrant (Step 1b, 1c)
2.  pip install redis qdrant-client (Step 1a)
3.  Add REDIS_URL + QDRANT_URL to .env (Step 1d)
4.  Update config.py (Step 1e)
5.  Create redis_service.py (Step 2)
6.  Create qdrant_service.py (Step 3)
7.  Create memory_rag.py (Step 4)
8.  Create kpi_tracker.py (Step 5)
9.  Create adaptive_quiz.py (Step 6)
10. Create clustering_service.py (Step 7)
11. Create intelligence.py router (Step 8)
12. Update main.py — register router + ensure_collections (Step 9)
13. Update qa.py — use unified_ask() (Step 10)
14. Update quiz.py — use adaptive_quiz() (Step 11)
15. Update quiz.py — store M₂ errors after evaluate (Step 12)
16. Run migration script: python scripts/migrate_chromadb_to_qdrant.py (Step 15)
17. Create KPIDashboard.jsx (Step 13)
18. Create LessonPlanModal.jsx (Step 14)
19. Run full verification + KPI benchmarks (Step 16)
```

> ⚠️ **Frontend headers:** All API calls from the frontend must now include:
> - `X-Session-Id: <uuid>` (generate once per browser session, store in sessionStorage)
> - `X-User-Id: <user_id>` (from localStorage after Phase 4 JWT login)
> These headers activate M₁ and M₂ memory for every request.
