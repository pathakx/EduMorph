"""
EduMorph+ - Teacher Router
Endpoints for classroom analytics, remedial generation, and quiz deployment.
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services import teacher_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/teacher", tags=["Teacher"])


# ── Request/Response Models ──────────────────────────────────────────────────

class HeatmapResponse(BaseModel):
    rows: list[dict]
    topics: list[str]
    student_count: int

class AlertsResponse(BaseModel):
    alerts: list[dict]
    total_alerts: int

class CoverageRequest(BaseModel):
    uploaded_topics: list[str]
    tested_topics: list[str]

class RemedialRequest(BaseModel):
    topic: str
    failing_concepts: list[str] = []

class RemedialResponse(BaseModel):
    topic: str
    worksheet_markdown: str

class DeployQuizRequest(BaseModel):
    quiz_data: dict
    student_ids: list[str]

class ShareWorksheetRequest(BaseModel):
    worksheet_markdown: str
    topic: str
    student_ids: list[str]


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/heatmap", response_model=HeatmapResponse)
async def get_class_heatmap():
    """Return mastery heatmap rows for all students across all topics."""
    try:
        rows = teacher_service.compute_class_heatmap()
        data = teacher_service.get_mock_data()
        return HeatmapResponse(
            rows=rows,
            topics=data["topics"],
            student_count=len(data["students"])
        )
    except Exception as e:
        logger.error(f"Heatmap error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/alerts", response_model=AlertsResponse)
async def get_alerts():
    """Return AI-flagged alerts for struggling topic clusters."""
    try:
        alerts = teacher_service.compute_alerts()
        return AlertsResponse(alerts=alerts, total_alerts=len(alerts))
    except Exception as e:
        logger.error(f"Alerts error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/coverage")
async def get_coverage(request: CoverageRequest):
    """Return syllabus coverage stats."""
    try:
        return teacher_service.compute_coverage(
            request.uploaded_topics, request.tested_topics
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/generate-remedial", response_model=RemedialResponse)
async def generate_remedial(request: RemedialRequest):
    """Generate a remedial worksheet for a struggling topic using the LLM."""
    try:
        worksheet = await teacher_service.generate_remedial_worksheet(
            request.topic, request.failing_concepts
        )
        return RemedialResponse(topic=request.topic, worksheet_markdown=worksheet)
    except Exception as e:
        logger.error(f"Remedial generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/deploy-quiz")
async def deploy_quiz(request: DeployQuizRequest):
    """Deploy a quiz to specific students."""
    try:
        record = teacher_service.deploy_quiz(request.quiz_data, request.student_ids)
        return {"success": True, "deployment": record}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/share-worksheet")
async def share_worksheet(request: ShareWorksheetRequest):
    """Share a generated worksheet with specific students."""
    try:
        record = teacher_service.share_worksheet(
            request.worksheet_markdown, request.topic, request.student_ids
        )
        return {"success": True, "record": record}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/students")
async def get_students():
    """Return mock student list for Phase 2."""
    try:
        data = teacher_service.get_mock_data()
        return {"students": data["students"]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
