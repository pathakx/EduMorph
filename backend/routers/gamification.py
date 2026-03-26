"""EduMorph+ — Gamification endpoints"""
from fastapi import APIRouter, HTTPException
from backend.services.db_service import (
    get_user_xp_summary, get_user_badges, get_leaderboard, award_xp
)

router = APIRouter(prefix="/gamification", tags=["Gamification"])


@router.get("/xp/{user_id}")
async def xp_summary(user_id: str):
    try:
        return get_user_xp_summary(user_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/badges/{user_id}")
async def user_badges(user_id: str):
    try:
        return {"badges": get_user_badges(user_id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/leaderboard")
async def leaderboard(limit: int = 10):
    try:
        return {"leaderboard": get_leaderboard(limit)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/award/{user_id}/{action}")
async def award(user_id: str, action: str):
    try:
        return award_xp(user_id, action)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
