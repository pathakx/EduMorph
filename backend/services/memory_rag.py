"""
EduMorph+ — Unified Memory RAG
R = LLM(Q, Retrieve(M₁), Retrieve(M₂), Retrieve(M₃))
"""
import logging
import time
from backend.services import redis_service, qdrant_service
from backend.services.llm_service import get_llm_service

# Create dummy KPI functions temporarily until Step 5 is complete
def record_query_latency(ms): pass
def record_cache_hit(is_hit=True): pass

try:
    from backend.services.kpi_tracker import record_query_latency, record_cache_hit
except ImportError:
    pass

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
