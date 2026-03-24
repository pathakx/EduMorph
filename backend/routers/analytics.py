"""EduMorph+ — Analytics Router (Phase 3)"""
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.services import db_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analytics", tags=["Analytics"])


class StudyPathRequest(BaseModel):
    user_id: str
    exam_date: str   # ISO date string e.g. "2026-04-15"
    subject: str = "General"


@router.get("/mastery/{user_id}")
async def get_mastery(user_id: str):
    try:
        return {"mastery": db_service.get_user_mastery(user_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history/{user_id}")
async def get_history(user_id: str):
    try:
        return {"history": db_service.get_user_quiz_history(user_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/readiness/{user_id}")
async def get_readiness(user_id: str):
    try:
        score = db_service.get_exam_readiness(user_id)
        return {"exam_readiness_pct": score}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/benchmarks/{user_id}")
async def get_benchmarks(user_id: str):
    try:
        return {"benchmarks": db_service.get_peer_benchmarks(user_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/engagement")
async def get_engagement():
    try:
        return {"engagement": db_service.get_engagement_summary()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/heatmap")
async def get_heatmap_db():
    try:
        rows = db_service.get_class_heatmap_db()
        return {"rows": rows}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/run-diagnostic")
async def run_diagnostic():
    try:
        alerts = db_service.run_ai_diagnostic()
        return {"alerts_generated": len(alerts), "alerts": alerts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/study-path")
async def generate_study_path(request: StudyPathRequest):
    try:
        from backend.services.db_service import get_user_mastery
        from backend.services.llm_service import get_llm_service
        from datetime import date

        mastery = get_user_mastery(request.user_id)
        weak = sorted(mastery, key=lambda x: x["mastery_score"])[:5]
        days_left = (date.fromisoformat(request.exam_date) - date.today()).days

        if days_left <= 0:
            raise HTTPException(status_code=400, detail="Exam date must be in the future")

        weak_text = "\n".join(
            f"- {m['topic']}: {round(m['mastery_score'])}% mastery ({m['attempts']} attempts)"
            for m in weak
        ) or "- No quiz data yet; cover all topics equally"

        prompt = f"""A student is preparing for a {request.subject} exam in {days_left} days.
Their weakest topics (from quiz history):
{weak_text}

Generate a JSON array of daily study tasks. Each element:
{{"day": 1, "date": "YYYY-MM-DD", "topic": "...", "task": "...", "duration_min": 45}}

Cover {min(days_left, 14)} days. Prioritize weak topics. Output ONLY the JSON array."""

        llm = get_llm_service()
        import json, re
        resp = llm.client.chat.completions.create(
            model=llm.settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3, max_tokens=1500
        )
        raw = resp.choices[0].message.content.strip()
        match = re.search(r"\[[\s\S]*\]", raw)
        plan = json.loads(match.group(0)) if match else []
        return {"study_plan": plan, "days_left": days_left, "exam_date": request.exam_date}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
