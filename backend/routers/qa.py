"""
EduMorph RAG - Question-Answer Router
Endpoints for asking questions and system health.
"""

import time
import logging
import json

from fastapi import APIRouter, HTTPException, status, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from pydantic import BaseModel

from backend.services.memory_rag import unified_ask

from backend.services.memory_rag import unified_ask

from backend.config import get_settings
from backend.models import (
    QuestionRequest,
    AnswerResponse,
    SourceChunk,
    HealthResponse,
    SystemStats,
    ErrorResponse
)
from backend.services.vector_store import get_vector_store
from backend.services.llm_service import get_llm_service

logger = logging.getLogger(__name__)
limiter = Limiter(key_func=get_remote_address)
router = APIRouter(tags=["Question-Answering"])


class StreamQuestionRequest(BaseModel):
    question: str
    history: list[dict] = []  # [{"role": "user"|"assistant", "content": "..."}]


@router.post(
    "/ask",
    response_model=AnswerResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid question"},
        503: {"model": ErrorResponse, "description": "LLM service unavailable"}
    }
)
@limiter.limit("20/minute")
async def ask_question(request: Request, body: QuestionRequest = None):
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
    try:
        from backend.services.kpi_tracker import record_hallucination_flag
        record_hallucination_flag("[" not in result["answer"])
    except ImportError:
        pass

    return AnswerResponse(
        success=True,
        question=body.question,
        answer=result["answer"],
        sources=[SourceChunk(
            document_id="unknown",
            document_name=s["filename"],
            chunk_id=s.get("chunk_id", ""),
            content_preview="",
            relevance_score=s["score"]
        ) for s in result["sources"]],
        processing_time_ms=result["latency_ms"]
    )


@router.post("/ask/stream", tags=["Question-Answering"])
@limiter.limit("20/minute")
async def ask_stream(request: Request, body: StreamQuestionRequest):
    """Streaming version of /ask — returns Server-Sent Events (SSE)."""
    question = body.question.strip()
    if len(question) < 3:
        raise HTTPException(status_code=400, detail="Question too short")

    vector_store = get_vector_store()
    llm_service = get_llm_service()

    if not llm_service.is_configured():
        raise HTTPException(status_code=503, detail="LLM not configured")

    results = vector_store.query(query_text=question, n_results=5) if vector_store.has_documents() else {}
    docs = results.get("documents", [[]])[0] if results else []
    context = "\n\n---\n\n".join(docs) if docs else "No relevant context found in uploaded materials."

    messages = [
        {"role": "system", "content": f"You are an educational AI assistant. Answer ONLY from the context below. Cite sources when possible.\n\nContext:\n{context}"},
        *body.history[-6:],  # last 3 turns for memory
        {"role": "user", "content": question}
    ]

    async def event_generator():
        try:
            stream = llm_service.client.chat.completions.create(
                model=llm_service.settings.llm_model,
                messages=messages,
                stream=True,
                temperature=0.2,
                max_tokens=1024
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    yield f"data: {json.dumps({'token': delta})}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


@router.get(
    "/health",
    response_model=HealthResponse
)
async def health_check():
    """
    Check system health and readiness.
    
    Returns:
        System status, version, and component readiness
    """
    try:
        settings = get_settings()
        vector_store = get_vector_store()
        llm_service = get_llm_service()
        
        stats = vector_store.get_stats()
        
        return HealthResponse(
            status="healthy" if llm_service.is_configured() else "degraded",
            version=settings.app_version,
            documents_loaded=stats["total_documents"],
            vector_store_ready=True
        )
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return HealthResponse(
            status="unhealthy",
            version=get_settings().app_version,
            documents_loaded=0,
            vector_store_ready=False
        )


@router.get(
    "/stats",
    response_model=SystemStats
)
async def get_system_stats():
    """
    Get detailed system statistics.
    
    Returns:
        Document counts, model information, and system metrics
    """
    try:
        settings = get_settings()
        vector_store = get_vector_store()
        stats = vector_store.get_stats()
        
        return SystemStats(
            total_documents=stats["total_documents"],
            total_chunks=stats["total_chunks"],
            embedding_model=settings.embedding_model,
            llm_model=settings.llm_model
        )
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get system stats: {str(e)}"
        )
