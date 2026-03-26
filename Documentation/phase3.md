# Phase 3 — Analytics Engine & Long-Term Memory

> **Goal:** Replace mock data (Phase 2) with a real **Neon PostgreSQL** database, capture quiz results & engagement events, run AI diagnostics, and add student analytics (Radar, Exam Readiness, Study Path, Peer Benchmarking).
> **Prerequisite:** Phase 2 complete ✅

---

## 📋 Prerequisites Checklist

- [ ] Phase 2 complete (Teacher Dashboard working with mock data)
- [ ] Neon PostgreSQL account — copy your connection string from [Neon console](https://console.neon.tech)
- [ ] Install backend deps: `pip install psycopg2-binary python-dotenv` ✅ (already done)
- [ ] Install frontend deps: `cd frontend && npm install recharts`

---

## 🗂️ Files to Create / Modify

### New Files
| Path | Description |
|---|---|
| `backend/services/db_service.py` | psycopg2 connection pool + all DB operations |
| `backend/routers/analytics.py` | Analytics API endpoints |
| `scripts/run_migrations.py` | One-time schema creation script |
| `frontend/src/components/KnowledgeRadar.jsx` | Radar chart (recharts) |
| `frontend/src/components/ExamReadinessBar.jsx` | Circular progress indicator |
| `frontend/src/components/StudyPathPlanner.jsx` | Date-picker → AI Gantt chart |
| `frontend/src/components/PeerBenchmark.jsx` | Anonymized comparison cards |
| `frontend/src/components/EngagementTable.jsx` | Student engagement metrics |
| `frontend/src/components/ProgressAnalytics.jsx` | Replaces existing Dashboard.jsx |

### Modified Files
| Path | What Changes |
|---|---|
| `.env` | Add `DATABASE_URL` (Neon connection string) |
| `backend/config.py` | Add `database_url` + `default_user_id` fields ✅ (already done) |
| `backend/main.py` | Register analytics router |
| `backend/routers/quiz.py` | Save results to DB after evaluation |
| `backend/services/teacher_service.py` | Read real DB instead of mock JSON |
| `frontend/src/api/ragApi.js` | Add analytics API calls (use `API_BASE` not `BASE_URL`) |
| `frontend/src/App.jsx` | Route `progress` view to new ProgressAnalytics |

---

## 🗃️ Step 1 — Database Schema (Run via Migration Script)

Create `scripts/run_migrations.py` — run this **once** to create all tables and seed students:

```python
"""
EduMorph+ — Neon PostgreSQL Migration Script
Run once: python scripts/run_migrations.py
"""
import os, sys
sys.path.insert(0, os.path.abspath("."))

from backend.config import get_settings
import psycopg2

def run():
    settings = get_settings()
    conn = psycopg2.connect(settings.database_url)
    cur = conn.cursor()

    cur.execute("""
    -- Enable UUID generation
    CREATE EXTENSION IF NOT EXISTS "pgcrypto";

    -- Users table
    CREATE TABLE IF NOT EXISTS users (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      name TEXT NOT NULL,
      role TEXT NOT NULL DEFAULT 'student',
      created_at TIMESTAMPTZ DEFAULT now()
    );

    -- Quiz attempts
    CREATE TABLE IF NOT EXISTS quiz_attempts (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      user_id UUID REFERENCES users(id) ON DELETE CASCADE,
      quiz_id TEXT NOT NULL,
      topic TEXT,
      score INTEGER NOT NULL,
      total_questions INTEGER,
      incorrect_concepts TEXT[],
      strong_areas TEXT[],
      weak_areas TEXT[],
      taken_at TIMESTAMPTZ DEFAULT now()
    );

    -- Concept mastery
    CREATE TABLE IF NOT EXISTS concept_mastery (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      user_id UUID REFERENCES users(id) ON DELETE CASCADE,
      topic TEXT NOT NULL,
      mastery_score FLOAT DEFAULT 0.0,
      attempts INTEGER DEFAULT 0,
      last_updated TIMESTAMPTZ DEFAULT now(),
      UNIQUE(user_id, topic)
    );

    -- Engagement events
    CREATE TABLE IF NOT EXISTS engagement_events (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      user_id UUID REFERENCES users(id) ON DELETE CASCADE,
      event_type TEXT NOT NULL,
      metadata JSONB DEFAULT '{}',
      occurred_at TIMESTAMPTZ DEFAULT now()
    );

    -- Teacher alerts
    CREATE TABLE IF NOT EXISTS teacher_alerts (
      id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
      topic TEXT NOT NULL,
      failing_pct INTEGER,
      failing_count INTEGER,
      total_students INTEGER,
      severity TEXT DEFAULT 'medium',
      message TEXT,
      resolved BOOLEAN DEFAULT false,
      created_at TIMESTAMPTZ DEFAULT now()
    );
    """)

    # Seed 5 demo students (skip if already exist)
    cur.execute("SELECT count(*) FROM users WHERE role='student'")
    if cur.fetchone()[0] == 0:
        cur.execute("""
        INSERT INTO users (name, role) VALUES
          ('Aarav Shah', 'student'),
          ('Priya Verma', 'student'),
          ('Rohan Patel', 'student'),
          ('Sneha Iyer', 'student'),
          ('Karan Mehta', 'student');
        """)
        print("Seeded 5 demo students.")

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Migration complete. All tables created.")

if __name__ == "__main__":
    run()
```

**Run it once:**
```powershell
python scripts/run_migrations.py
```

---

## 🔧 Step 2 — Add Neon Credentials to `.env`

```env
# Add to existing .env file:
DATABASE_URL=postgresql://neondb_owner:<password>@<host>/neondb?sslmode=require&channel_binding=require
DEFAULT_USER_ID=           # Paste the UUID of Aarav Shah after running migration
```

> To get `DEFAULT_USER_ID`, run after migration:
> ```powershell
> # In Python shell:
> from backend.services.db_service import get_db_conn
> conn = get_db_conn()
> cur = conn.cursor()
> cur.execute("SELECT id FROM users WHERE name='Aarav Shah'")
> print(cur.fetchone()[0])
> ```

---

## 🔧 Step 3 — Update `backend/config.py` ✅ Already Done

The fields below are already added (Steps 277 from Phase 2 fix):

```python
# These are already in backend/config.py:
database_url: str = Field(default="", env="DATABASE_URL")
default_user_id: str = Field(default="", env="DEFAULT_USER_ID")
```

No changes needed here — move on to Step 4.

---

## 🔧 Step 4 — Create `backend/services/db_service.py`

```python
"""
EduMorph+ - Database Service (Neon PostgreSQL via psycopg2)
All database read/write operations for Phase 3.
"""
import json
import logging
from contextlib import contextmanager
from backend.config import get_settings

logger = logging.getLogger(__name__)


# ── Connection helper ─────────────────────────────────────────────────────────

def get_db_conn():
    """Open a new psycopg2 connection to Neon. Always close after use."""
    import psycopg2
    s = get_settings()
    if not s.database_url:
        raise RuntimeError("DATABASE_URL must be set in .env")
    return psycopg2.connect(s.database_url)


@contextmanager
def db_cursor():
    """Context manager: yields (conn, cur), commits on success, rolls back on error."""
    conn = get_db_conn()
    cur = conn.cursor()
    try:
        yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def _row_to_dict(cur, rows):
    """Convert psycopg2 rows to list of dicts using cursor description."""
    cols = [desc[0] for desc in cur.description]
    return [dict(zip(cols, row)) for row in rows]


# ── Quiz Results ──────────────────────────────────────────────────────────────

def save_quiz_attempt(user_id: str, quiz_id: str, topic: str,
                      score: int, total_questions: int,
                      incorrect_concepts: list, strong_areas: list, weak_areas: list):
    with db_cursor() as (conn, cur):
        cur.execute("""
            INSERT INTO quiz_attempts
              (user_id, quiz_id, topic, score, total_questions,
               incorrect_concepts, strong_areas, weak_areas)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id, quiz_id, topic or "General", score, total_questions,
            incorrect_concepts, strong_areas, weak_areas
        ))
    _update_mastery(user_id, topic or "General", score)


def _update_mastery(user_id: str, topic: str, new_score: int):
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT mastery_score, attempts FROM concept_mastery
            WHERE user_id = %s AND topic = %s
        """, (user_id, topic))
        row = cur.fetchone()
        if row:
            old_mastery, attempts = row
            attempts += 1
            new_mastery = round((old_mastery * (attempts - 1) + new_score) / attempts, 1)
            cur.execute("""
                UPDATE concept_mastery
                SET mastery_score = %s, attempts = %s, last_updated = now()
                WHERE user_id = %s AND topic = %s
            """, (new_mastery, attempts, user_id, topic))
        else:
            cur.execute("""
                INSERT INTO concept_mastery (user_id, topic, mastery_score, attempts)
                VALUES (%s, %s, %s, 1)
            """, (user_id, topic, float(new_score)))


# ── Engagement Events ─────────────────────────────────────────────────────────

def log_event(user_id: str, event_type: str, metadata: dict = {}):
    """Fire-and-forget engagement event logging."""
    try:
        with db_cursor() as (conn, cur):
            cur.execute("""
                INSERT INTO engagement_events (user_id, event_type, metadata)
                VALUES (%s, %s, %s)
            """, (user_id, event_type, json.dumps(metadata)))
    except Exception as e:
        logger.warning(f"Event log failed (non-critical): {e}")


# ── Student Analytics ─────────────────────────────────────────────────────────

def get_user_mastery(user_id: str) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT topic, mastery_score, attempts, last_updated
            FROM concept_mastery WHERE user_id = %s
        """, (user_id,))
        return _row_to_dict(cur, cur.fetchall())


def get_user_quiz_history(user_id: str, limit: int = 20) -> list:
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT quiz_id, topic, score, total_questions, taken_at
            FROM quiz_attempts
            WHERE user_id = %s
            ORDER BY taken_at DESC LIMIT %s
        """, (user_id, limit))
        return _row_to_dict(cur, cur.fetchall())


def get_exam_readiness(user_id: str) -> float:
    """Weighted average of last 5 quiz scores (most recent = highest weight)."""
    history = get_user_quiz_history(user_id, limit=5)
    if not history:
        return 0.0
    scores = [row["score"] for row in history]
    weights = list(range(len(scores), 0, -1))
    return round(sum(s * w for s, w in zip(scores, weights)) / sum(weights), 1)


# ── Teacher / Classroom Analytics ─────────────────────────────────────────────

def get_all_students() -> list:
    with db_cursor() as (conn, cur):
        cur.execute("SELECT id, name, role, created_at FROM users WHERE role = 'student'")
        return _row_to_dict(cur, cur.fetchall())


def get_class_heatmap_db() -> list:
    """Returns [{student_id, student_name, topic, score, status, attempts}]"""
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT u.id AS student_id, u.name AS student_name,
                   cm.topic, cm.mastery_score, cm.attempts
            FROM users u
            JOIN concept_mastery cm ON cm.user_id = u.id
            WHERE u.role = 'student'
            ORDER BY u.name, cm.topic
        """)
        rows = []
        for r in cur.fetchall():
            score = float(r[3])
            rows.append({
                "student_id": str(r[0]),
                "student_name": r[1],
                "topic": r[2],
                "score": round(score),
                "status": "green" if score >= 75 else "yellow" if score >= 50 else "red",
                "attempts": r[4]
            })
        return rows


def get_engagement_summary() -> list:
    """Returns per-student engagement counts."""
    with db_cursor() as (conn, cur):
        cur.execute("""
            SELECT u.id, u.name,
              COUNT(*) FILTER (WHERE ee.event_type = 'chat_question')      AS chat_questions,
              COUNT(*) FILTER (WHERE ee.event_type = 'flashcard_viewed')   AS flashcards_viewed,
              COUNT(*) FILTER (WHERE ee.event_type = 'quiz_completed')     AS quizzes_taken,
              COUNT(ee.id)                                                  AS total_events
            FROM users u
            LEFT JOIN engagement_events ee ON ee.user_id = u.id
            WHERE u.role = 'student'
            GROUP BY u.id, u.name
            ORDER BY u.name
        """)
        result = []
        for r in cur.fetchall():
            total = r[5] or 0
            result.append({
                "student_id": str(r[0]), "student_name": r[1],
                "chat_questions": r[2] or 0, "flashcards_viewed": r[3] or 0,
                "quizzes_taken": r[4] or 0, "total_events": total,
                "activity_status": "inactive" if total == 0 else "struggling" if total < 5 else "active"
            })
        return result


def run_ai_diagnostic() -> list:
    """Aggregate quiz_attempts to detect failing clusters and insert teacher_alerts."""
    with db_cursor() as (conn, cur):
        cur.execute("SELECT topic, score FROM quiz_attempts")
        attempts = cur.fetchall()

    topic_scores: dict = {}
    for topic, score in attempts:
        topic_scores.setdefault(topic, []).append(score)

    alerts = []
    for topic, scores in topic_scores.items():
        failing = [s for s in scores if s < 60]
        pct = round(len(failing) / len(scores) * 100)
        if pct > 50:
            severity = "high" if pct > 70 else "medium"
            alert = {
                "topic": topic, "failing_pct": pct,
                "failing_count": len(failing),
                "total_students": len(scores),
                "severity": severity,
                "message": f"{pct}% of students scored below 60 on '{topic}'"
            }
            with db_cursor() as (conn, cur):
                cur.execute("""
                    INSERT INTO teacher_alerts
                      (topic, failing_pct, failing_count, total_students, severity, message)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (topic, pct, len(failing), len(scores), severity, alert["message"]))
            alerts.append(alert)
    return alerts


def get_peer_benchmarks(user_id: str) -> list:
    """Compare user's mastery scores against class averages."""
    user_mastery = {r["topic"]: r["mastery_score"] for r in get_user_mastery(user_id)}
    with db_cursor() as (conn, cur):
        cur.execute("SELECT topic, mastery_score FROM concept_mastery")
        all_rows = cur.fetchall()

    topic_class: dict = {}
    for topic, score in all_rows:
        topic_class.setdefault(topic, []).append(float(score))

    result = []
    for topic, scores in topic_class.items():
        class_avg = sum(scores) / len(scores)
        user_score = user_mastery.get(topic, 0)
        scores_sorted = sorted(scores, reverse=True)
        user_rank_pct = round((scores_sorted.index(
            min(scores_sorted, key=lambda x: abs(x - user_score))
        ) + 1) / len(scores_sorted) * 100)
        result.append({
            "topic": topic,
            "user_score": round(user_score),
            "class_avg": round(class_avg),
            "percentile": 100 - user_rank_pct,
            "diff": round(user_score - class_avg)
        })
    return result
```

---

## 🔧 Step 5 — Create `backend/routers/analytics.py`

```python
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
        from backend.services.db_service import get_user_mastery, get_supabase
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
```

---

## 🔧 Step 6 — Register Routers + Hook Quiz Evaluation to DB

### 6a — `backend/main.py`

```python
# Add to imports (line 13):
from backend.routers import documents, qa, quiz, flashcards, teacher, analytics  # ← add analytics

# Add router (after existing include_router lines):
app.include_router(analytics.router)
```

### 6b — `backend/routers/quiz.py` — save results after evaluation

At the end of the `evaluate_quiz` function, just before the `return QuizEvaluateResponse(...)` statement, insert:

```python
# Save quiz result to Neon PostgreSQL (Phase 3)
try:
    from backend.services import db_service
    from backend.config import get_settings
    user_id = get_settings().default_user_id
    if user_id:
        db_service.save_quiz_attempt(
            user_id=user_id,
            quiz_id=request.quiz_id,
            topic=request.questions[0].get("topic", "General") if request.questions else "General",
            score=eval_data.get("overall_score", 0),
            total_questions=len(request.questions),
            incorrect_concepts=[
                concept
                for e in eval_data.get("evaluations", [])
                for concept in e.get("missing_concepts", [])
            ],
            strong_areas=eval_data.get("strong_areas", []),
            weak_areas=eval_data.get("weak_areas", [])
        )
except Exception as db_err:
    logger.warning(f"DB save skipped (non-critical): {db_err}")
```

### 6c — `backend/routers/qa.py` — log chat engagement

At the top of `ask_question`, after fetching the question, insert:

```python
# Log engagement event (Phase 3)
try:
    from backend.services import db_service
    from backend.config import get_settings
    uid = get_settings().default_user_id
    if uid:
        db_service.log_event(uid, "chat_question", {"question_preview": question[:80]})
except Exception:
    pass
```

---

## 🔧 Step 7 — Frontend: Add Analytics API Calls to `ragApi.js`

```javascript
// ── Student Analytics API ─────────────────────────────────────────────────
// ⚠️ Use API_BASE (the const declared at line 6), NOT BASE_URL (undefined)

export async function getUserMastery(userId) {
    const res = await fetch(`${API_BASE}/analytics/mastery/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch mastery');
    return res.json();
}

export async function getQuizHistory(userId) {
    const res = await fetch(`${API_BASE}/analytics/history/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch history');
    return res.json();
}

export async function getExamReadiness(userId) {
    const res = await fetch(`${API_BASE}/analytics/readiness/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch readiness');
    return res.json();
}

export async function getPeerBenchmarks(userId) {
    const res = await fetch(`${API_BASE}/analytics/benchmarks/${userId}`);
    if (!res.ok) throw new Error('Failed to fetch benchmarks');
    return res.json();
}

export async function generateStudyPath(userId, examDate, subject = 'General') {
    const res = await fetch(`${API_BASE}/analytics/study-path`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, exam_date: examDate, subject }),
    });
    if (!res.ok) throw new Error('Failed to generate study path');
    return res.json();
}

export async function runDiagnostic() {
    const res = await fetch(`${API_BASE}/analytics/run-diagnostic`, { method: 'POST' });
    if (!res.ok) throw new Error('Diagnostic failed');
    return res.json();
}

export async function getEngagementSummary() {
    const res = await fetch(`${API_BASE}/analytics/engagement`);
    if (!res.ok) throw new Error('Failed to fetch engagement');
    return res.json();
}
```

---

## 🔧 Step 8 — Frontend: `KnowledgeRadar.jsx`

```jsx
import { RadarChart, Radar, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from 'recharts';

export default function KnowledgeRadar({ mastery }) {
    if (!mastery || mastery.length === 0) {
        return (
            <div className="flex items-center justify-center h-48 text-gray-400 text-sm">
                Take quizzes to see your Knowledge Radar grow 🎯
            </div>
        );
    }

    const data = mastery.map(m => ({
        topic: m.topic.length > 12 ? m.topic.slice(0, 12) + '…' : m.topic,
        score: Math.round(m.mastery_score),
        fullMark: 100
    }));

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-1">🕸️ Knowledge Radar</h3>
            <p className="text-xs text-gray-400 mb-4">Your topic mastery from quiz history</p>
            <ResponsiveContainer width="100%" height={280}>
                <RadarChart data={data} margin={{ top: 10, right: 30, bottom: 10, left: 30 }}>
                    <PolarGrid stroke="#e5e7eb" />
                    <PolarAngleAxis dataKey="topic" tick={{ fontSize: 11, fill: '#6b7280' }} />
                    <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fontSize: 10 }} />
                    <Radar
                        name="Mastery"
                        dataKey="score"
                        stroke="#7c3aed"
                        fill="#7c3aed"
                        fillOpacity={0.25}
                        strokeWidth={2}
                    />
                    <Tooltip formatter={(v) => [`${v}%`, 'Mastery']} />
                </RadarChart>
            </ResponsiveContainer>
        </div>
    );
}
```

---

## 🔧 Step 9 — Frontend: `ExamReadinessBar.jsx`

```jsx
export default function ExamReadinessBar({ score }) {
    const pct = Math.min(100, Math.max(0, score || 0));
    const color = pct >= 75 ? '#22c55e' : pct >= 50 ? '#f59e0b' : '#ef4444';
    const radius = 54;
    const circumference = 2 * Math.PI * radius;
    const dashOffset = circumference - (pct / 100) * circumference;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5 flex flex-col items-center">
            <h3 className="font-bold text-gray-800 mb-4">📊 Exam Readiness</h3>
            <svg width="140" height="140" className="-rotate-90">
                <circle cx="70" cy="70" r={radius} fill="none" stroke="#e5e7eb" strokeWidth="12" />
                <circle
                    cx="70" cy="70" r={radius} fill="none"
                    stroke={color} strokeWidth="12"
                    strokeDasharray={circumference}
                    strokeDashoffset={dashOffset}
                    strokeLinecap="round"
                    style={{ transition: 'stroke-dashoffset 1s ease' }}
                />
            </svg>
            <div className="text-center -mt-20 mb-8">
                <span className="text-4xl font-black" style={{ color }}>{pct}%</span>
                <p className="text-xs text-gray-400 mt-1">Exam Ready</p>
            </div>
            <p className="text-xs text-center text-gray-500">
                {pct >= 75 ? '🟢 Well prepared! Keep it up.' : pct >= 50 ? '🟡 Almost there. Review weak topics.' : '🔴 Focus on weak areas now.'}
            </p>
        </div>
    );
}
```

---

## 🔧 Step 10 — Frontend: `StudyPathPlanner.jsx`

```jsx
import { useState } from 'react';
import { generateStudyPath } from '../api/ragApi';

const COLORS = ['bg-blue-100 text-blue-800', 'bg-purple-100 text-purple-800',
                 'bg-green-100 text-green-800', 'bg-yellow-100 text-yellow-800',
                 'bg-red-100 text-red-800'];

export default function StudyPathPlanner({ userId, subject }) {
    const [examDate, setExamDate] = useState('');
    const [plan, setPlan] = useState([]);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState('');

    const handleGenerate = async () => {
        if (!examDate) return;
        setLoading(true); setError('');
        try {
            const data = await generateStudyPath(userId, examDate, subject);
            setPlan(data.study_plan || []);
        } catch (e) {
            setError('Failed to generate study path. Try again.');
        } finally {
            setLoading(false);
        }
    };

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-1">📅 AI Study Path</h3>
            <p className="text-xs text-gray-400 mb-4">Enter your exam date to get a personalised day-by-day plan</p>

            <div className="flex space-x-3 mb-5">
                <input
                    type="date"
                    value={examDate}
                    min={new Date().toISOString().split('T')[0]}
                    onChange={e => setExamDate(e.target.value)}
                    className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-purple-400 outline-none"
                />
                <button
                    onClick={handleGenerate}
                    disabled={!examDate || loading}
                    className="px-4 py-2 bg-gradient-to-r from-purple-600 to-blue-600 text-white rounded-lg text-sm font-semibold hover:opacity-90 disabled:opacity-50 transition-opacity"
                >
                    {loading ? 'Generating…' : '⚡ Generate Plan'}
                </button>
            </div>

            {error && <p className="text-red-500 text-sm mb-3">{error}</p>}

            {plan.length > 0 && (
                <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                    {plan.map((item, i) => (
                        <div key={i} className={`flex items-start space-x-3 p-3 rounded-lg ${COLORS[i % COLORS.length]}`}>
                            <div className="text-xs font-bold whitespace-nowrap mt-0.5">Day {item.day}</div>
                            <div className="flex-1">
                                <p className="font-semibold text-sm">{item.topic}</p>
                                <p className="text-xs opacity-80">{item.task}</p>
                            </div>
                            <div className="text-xs whitespace-nowrap opacity-70">{item.duration_min} min</div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
```

---

## 🔧 Step 11 — Frontend: `PeerBenchmark.jsx`

```jsx
export default function PeerBenchmark({ benchmarks }) {
    if (!benchmarks || benchmarks.length === 0) {
        return <p className="text-gray-400 text-sm">Complete more quizzes to unlock peer comparisons.</p>;
    }

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">👥 Peer Benchmarking</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {benchmarks.map((b, i) => (
                    <div key={i} className="border border-gray-100 rounded-xl p-4 bg-gray-50">
                        <p className="font-semibold text-sm text-gray-700 mb-2">{b.topic}</p>
                        <div className="flex justify-between text-xs text-gray-500 mb-2">
                            <span>You: <strong className="text-gray-800">{b.user_score}%</strong></span>
                            <span>Class avg: <strong>{b.class_avg}%</strong></span>
                        </div>
                        <div className={`text-xs font-semibold px-2 py-1 rounded-full inline-block ${
                            b.percentile >= 70 ? 'bg-green-100 text-green-700'
                            : b.percentile >= 40 ? 'bg-yellow-100 text-yellow-700'
                            : 'bg-red-100 text-red-700'
                        }`}>
                            Top {100 - b.percentile}% of class
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 12 — Frontend: `EngagementTable.jsx`

```jsx
const STATUS_STYLES = {
    active:     'bg-green-100 text-green-700',
    struggling: 'bg-yellow-100 text-yellow-700',
    inactive:   'bg-red-100 text-red-700',
};

export default function EngagementTable({ engagement }) {
    if (!engagement || engagement.length === 0) return null;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📈 Student Engagement</h3>
            <div className="overflow-x-auto">
                <table className="min-w-full text-sm">
                    <thead>
                        <tr className="border-b border-gray-100">
                            {['Student','Chat Qs','Flashcards','Quizzes','Status'].map(h => (
                                <th key={h} className="text-left px-3 py-2 text-xs font-semibold text-gray-500">{h}</th>
                            ))}
                        </tr>
                    </thead>
                    <tbody>
                        {engagement.map((row, i) => (
                            <tr key={i} className="border-b border-gray-50 hover:bg-gray-50">
                                <td className="px-3 py-2 font-medium text-gray-800">{row.student_name}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.chat_questions}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.flashcards_viewed}</td>
                                <td className="px-3 py-2 text-center text-gray-600">{row.quizzes_taken}</td>
                                <td className="px-3 py-2">
                                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${STATUS_STYLES[row.activity_status]}`}>
                                        {row.activity_status}
                                    </span>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
```

---

## 🔧 Step 13 — Frontend: `ProgressAnalytics.jsx` (Replaces Dashboard.jsx for progress view)

```jsx
import { useState, useEffect } from 'react';
import KnowledgeRadar from './KnowledgeRadar';
import ExamReadinessBar from './ExamReadinessBar';
import StudyPathPlanner from './StudyPathPlanner';
import PeerBenchmark from './PeerBenchmark';
import { getUserMastery, getExamReadiness, getQuizHistory, getPeerBenchmarks } from '../api/ragApi';

// Hardcoded for Phase 3 (no auth yet — pull from localStorage or env)
const USER_ID = localStorage.getItem('edumorph_user_id') || '';

export default function ProgressAnalytics({ coachName, onBack }) {
    const [mastery, setMastery]       = useState([]);
    const [readiness, setReadiness]   = useState(0);
    const [history, setHistory]       = useState([]);
    const [benchmarks, setBenchmarks] = useState([]);
    const [loading, setLoading]       = useState(true);

    useEffect(() => {
        if (!USER_ID) { setLoading(false); return; }
        Promise.all([
            getUserMastery(USER_ID),
            getExamReadiness(USER_ID),
            getQuizHistory(USER_ID),
            getPeerBenchmarks(USER_ID),
        ]).then(([m, r, h, b]) => {
            setMastery(m.mastery || []);
            setReadiness(r.exam_readiness_pct || 0);
            setHistory(h.history || []);
            setBenchmarks(b.benchmarks || []);
        }).catch(console.error)
          .finally(() => setLoading(false));
    }, []);

    if (!USER_ID) return (
        <div className="text-center py-16 text-gray-500">
            <p className="text-lg font-semibold mb-2">No User ID configured</p>
            <p className="text-sm">Set <code className="bg-gray-100 px-1 rounded">DEFAULT_USER_ID</code> in your <code>.env</code> to see analytics.</p>
        </div>
    );

    if (loading) return (
        <div className="flex justify-center items-center h-48">
            <div className="w-8 h-8 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin" />
        </div>
    );

    return (
        <div className="space-y-6 pb-10">
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold text-gray-900">📊 Progress Analytics</h1>
                    {coachName && <p className="text-sm text-gray-500 mt-0.5">Workspace: {coachName}</p>}
                </div>
                <button onClick={onBack} className="text-sm text-gray-500 hover:text-gray-700">← Back</button>
            </div>

            {/* Top row: Radar + Readiness */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div className="md:col-span-2"><KnowledgeRadar mastery={mastery} /></div>
                <div><ExamReadinessBar score={readiness} /></div>
            </div>

            {/* Quiz history table */}
            {history.length > 0 && (
                <div className="bg-white rounded-xl border border-gray-200 p-5">
                    <h3 className="font-bold text-gray-800 mb-4">🗂️ Recent Quiz History</h3>
                    <div className="space-y-2">
                        {history.slice(0, 8).map((h, i) => (
                            <div key={i} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                                <div>
                                    <p className="font-semibold text-sm text-gray-800">{h.topic || 'General Quiz'}</p>
                                    <p className="text-xs text-gray-400">{new Date(h.taken_at).toLocaleDateString()}</p>
                                </div>
                                <span className={`text-lg font-bold ${
                                    h.score >= 75 ? 'text-green-600' : h.score >= 50 ? 'text-yellow-600' : 'text-red-600'
                                }`}>{h.score}%</span>
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* Study Path + Peer Benchmarks */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <StudyPathPlanner userId={USER_ID} subject={coachName || 'General'} />
                <PeerBenchmark benchmarks={benchmarks} />
            </div>
        </div>
    );
}
```

---

## 🔧 Step 14 — Wire `ProgressAnalytics` into `App.jsx`

```jsx
// Add import at top of App.jsx:
import ProgressAnalytics from './components/ProgressAnalytics';

// In renderMainContent(), replace the 'progress' case:
case 'progress':
    return (
        <ProgressAnalytics
            coachName={activeCoach?.subject}
            onBack={activeCoach ? () => setView('dashboard') : () => setView('welcome')}
        />
    );
```

---

## 🔧 Step 15 — Update `TeacherDashboard.jsx` to use Real DB

In `TeacherDashboard.jsx`, replace `getClassHeatmap()` and `getTeacherAlerts()` calls with:

```jsx
// Replace these two imports in TeacherDashboard.jsx:
import { getEngagementSummary, runDiagnostic } from '../api/ragApi';

// In loadData(), change to:
const [heatmap, alertsData, engagementData] = await Promise.all([
    fetch('/api/analytics/heatmap').then(r => r.json()),
    runDiagnostic(),   // runs AI diagnostic and returns fresh alerts
    getEngagementSummary(),
]);
setHeatmapData({ rows: heatmap.rows, topics: [...new Set(heatmap.rows.map(r => r.topic))], student_count: [...new Set(heatmap.rows.map(r => r.student_id))].length });
setAlerts(alertsData.alerts || []);
setEngagement(engagementData.engagement || []);

// Add EngagementTable to the render:
import EngagementTable from './EngagementTable';
// ... in JSX below the heatmap section:
<EngagementTable engagement={engagement} />
```

---

## ✅ Step 16 — Verification

### 16a — Backend tests

```powershell
# Restart backend first
python -m uvicorn backend.main:app --reload --port 8000

# Test analytics endpoints:
curl http://localhost:8000/analytics/heatmap
curl http://localhost:8000/analytics/engagement
curl -X POST http://localhost:8000/analytics/run-diagnostic
```

### 16b — Seed some data first (run this once)

```powershell
# POST a quiz evaluation to seed real data:
curl -X POST http://localhost:8000/quiz/evaluate ^
  -H "Content-Type: application/json" ^
  -d "{\"quiz_id\":\"test01\",\"questions\":[{\"id\":1,\"question\":\"What is inertia?\",\"expected_answer\":\"Resistance to change in motion\",\"key_concepts\":[\"inertia\"],\"difficulty\":\"medium\"}],\"answers\":[{\"question_id\":1,\"answer\":\"Object stays at rest\"}]}"
```

### 16c — Frontend visual checks

1. Go to `http://localhost:3000` → navigate to **Progress**
2. ✅ Knowledge Radar shows topic mastery scores
3. ✅ Exam Readiness circular gauge animates to correct %
4. ✅ Study Path Planner: enter a future date → plan generates
5. ✅ Peer Benchmarking cards show percentile rankings
6. Switch to **Teacher mode** → ✅ Engagement Table shows student activity

---

## 📁 Final File Structure After Phase 3

```
backend/
├── routers/
│   ├── quiz.py              ← MODIFIED (save to DB)
│   ├── qa.py               ← MODIFIED (log events)
│   └── analytics.py        ← NEW
├── services/
│   └── db_service.py       ← NEW

frontend/src/
├── api/
│   └── ragApi.js           ← MODIFIED (analytics calls)
├── components/
│   ├── KnowledgeRadar.jsx         ← NEW
│   ├── ExamReadinessBar.jsx       ← NEW
│   ├── StudyPathPlanner.jsx       ← NEW
│   ├── PeerBenchmark.jsx          ← NEW
│   ├── EngagementTable.jsx        ← NEW
│   └── ProgressAnalytics.jsx      ← NEW
└── App.jsx                        ← MODIFIED (progress route)
```

---

## ⚡ Quick-Start Order

```
1.  Create Supabase project → run SQL schema (Step 1)
2.  Add SUPABASE_URL + SUPABASE_KEY to .env (Step 2)
3.  pip install supabase (prerequisites)
4.  cd frontend && npm install recharts (prerequisites)
5.  Edit backend/config.py (Step 3)
6.  Create backend/services/db_service.py (Step 4)
7.  Create backend/routers/analytics.py (Step 5)
8.  Edit backend/main.py (Step 6a)
9.  Edit backend/routers/quiz.py (Step 6b)
10. Edit backend/routers/qa.py (Step 6c)
11. Add analytics calls to ragApi.js (Step 7)
12. Create KnowledgeRadar.jsx (Step 8)
13. Create ExamReadinessBar.jsx (Step 9)
14. Create StudyPathPlanner.jsx (Step 10)
15. Create PeerBenchmark.jsx (Step 11)
16. Create EngagementTable.jsx (Step 12)
17. Create ProgressAnalytics.jsx (Step 13)
18. Edit App.jsx — progress route (Step 14)
19. Update TeacherDashboard.jsx (Step 15)
20. Restart backend → seed data → verify (Step 16)
```

> ⚠️ **Phase 3 uses real Supabase data.** Set `DEFAULT_USER_ID` in `.env` to the UUID of a seeded student row from the `users` table to test student analytics.
