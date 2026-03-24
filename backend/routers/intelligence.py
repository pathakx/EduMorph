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
