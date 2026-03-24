"""EduMorph+ — Auth Router: sign-up, login, token (Neon PostgreSQL / psycopg2)"""
import uuid
import logging
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr
from backend.middleware.auth import hash_password, verify_password, create_access_token, get_current_user
from backend.services.db_service import db_cursor

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Auth"])


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str = "student"  # "student" | "teacher"


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/signup")
async def signup(request: SignUpRequest):
    """Create a new user account."""
    with db_cursor() as (conn, cur):
        # Check if email already exists
        cur.execute("SELECT id FROM users WHERE email = %s", (request.email,))
        if cur.fetchone():
            raise HTTPException(status_code=400, detail="Email already registered")

        user_id = str(uuid.uuid4())
        hashed = hash_password(request.password)
        cur.execute("""
            INSERT INTO users (id, name, email, password_hash, role)
            VALUES (%s::uuid, %s, %s, %s, %s)
        """, (user_id, request.name, request.email, hashed, request.role))

    token = create_access_token({"sub": user_id, "role": request.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "name": request.name, "role": request.role}
    }


@router.post("/token")
async def login(request: LoginRequest):
    """Authenticate and receive a JWT token."""
    try:
        with db_cursor() as (conn, cur):
            cur.execute(
                "SELECT id, name, role, password_hash FROM users WHERE email = %s",
                (request.email,)
            )
            row = cur.fetchone()

        if not row:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        user_id, name, role, password_hash = row
        if not password_hash or not verify_password(request.password, password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        token = create_access_token({"sub": str(user_id), "role": role})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {"id": str(user_id), "name": name, "role": role}
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="An error occurred during authentication")


@router.get("/me")
async def me(current_user: dict = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user
