"""EduMorph+ — Multimodal router (image Q&A, knowledge graph)"""
import io
import logging
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from backend.services import vision_service, knowledge_graph
from backend.services.qdrant_service import query_curriculum
from backend.services.db_service import award_xp

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/multimodal", tags=["Multimodal"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


@router.post("/ask-image")
async def ask_with_image(
    question: str = Form(...),
    user_id: str = Form(default=""),
    file: UploadFile = File(...)
):
    """Accept an image + question, return educational explanation."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported image type: {file.content_type}")
    try:
        image_bytes = await file.read()
        # Get curriculum context relevant to the question
        chunks = query_curriculum(question, n_results=3)
        ctx = [c["text"] for c in chunks]
        answer = await vision_service.analyze_image(image_bytes, file.content_type, question, ctx)
        # Award XP for engagement
        xp_result = award_xp(user_id, "chat_question") if user_id else {}
        return {"answer": answer, "question": question, "xp": xp_result}
    except Exception as e:
        logger.error(f"Image Q&A error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/knowledge-graph")
async def get_knowledge_graph():
    """Return full knowledge graph as JSON for D3.js."""
    return knowledge_graph.get_graph_json()


@router.get("/knowledge-graph/related/{concept}")
async def get_related(concept: str, depth: int = 2):
    """Get concepts related to a given concept within N hops."""
    related = knowledge_graph.get_related_concepts(concept, depth)
    return {"concept": concept, "related": related, "depth": depth}
