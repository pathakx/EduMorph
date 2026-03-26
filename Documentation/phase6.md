# Phase 6 — Multimodal, Gamification, i18n & LMS Integration

> **Goal:** Evolve EduMorph+ beyond text-only RAG into a fully multimodal, gamified, multilingual platform with enterprise LMS integration (Moodle / Canvas) and a Knowledge Graph-enhanced retrieval pipeline.
> **Prerequisite:** Phase 5 ✅ (Redis M₁, Qdrant M₂/M₃, JWT, Supabase all running)

---

## 🗂️ Files to Create / Modify

### New Files
| Path | Description |
|---|---|
| `backend/services/vision_service.py` | Image/diagram analysis via Groq Vision or GPT-4o |
| `backend/services/knowledge_graph.py` | NetworkX-based concept relationship graph |
| `backend/routers/multimodal.py` | Image Q&A + diagram upload endpoints |
| `backend/routers/lms.py` | LMS webhook receiver (Moodle/Canvas) |
| `backend/services/lms_service.py` | LMS event parsing and sync logic |
| `frontend/src/i18n/` | Translation JSON files (en, hi, mr, ta) |
| `frontend/src/hooks/useTranslation.js` | i18n hook |
| `frontend/src/components/GamificationBar.jsx` | XP bar, streaks, level badge |
| `frontend/src/components/Leaderboard.jsx` | Anonymized class leaderboard |
| `frontend/src/components/BadgeGallery.jsx` | Achievement badges display |
| `frontend/src/components/ImageUploadChat.jsx` | Chat with image/diagram upload |
| `frontend/src/components/KnowledgeGraphViewer.jsx` | Interactive concept map (D3.js) |
| `manifest.json` | PWA manifest for mobile install |
| `frontend/public/sw.js` | Service worker for offline support |

### Modified Files
| Path | What Changes |
|---|---|
| `backend/routers/qa.py` | Add image context to `/ask` |
| `backend/services/db_service.py` | Add XP, badges, streak tables |
| `backend/main.py` | Register multimodal + lms routers |
| `frontend/src/App.jsx` | Add i18n context, leaderboard route |
| `frontend/src/index.html` | Add PWA meta tags + manifest link |
| `requirements.txt` | Add networkx, Pillow, httpx |

---

## 📦 Step 1 — Install Dependencies

```powershell
# Backend
pip install networkx Pillow httpx

# Frontend
cd frontend
npm install d3 react-i18next i18next
```

Add to `requirements.txt`:
```
networkx==3.3
Pillow==10.4.0
httpx==0.27.0
```

---

## 🗃️ Step 2 — Supabase Schema Updates (Gamification)

Run in **Supabase → SQL Editor**:

```sql
-- XP and levels
ALTER TABLE users
  ADD COLUMN xp INTEGER DEFAULT 0,
  ADD COLUMN level INTEGER DEFAULT 1,
  ADD COLUMN streak_days INTEGER DEFAULT 0,
  ADD COLUMN last_active DATE;

-- Badges
CREATE TABLE badges (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id) ON DELETE CASCADE,
  badge_type TEXT NOT NULL,   -- 'first_quiz'|'streak_7'|'perfect_score'|'top_10pct' etc.
  awarded_at TIMESTAMPTZ DEFAULT now()
);

-- Leaderboard view
CREATE VIEW leaderboard AS
  SELECT id, name, xp, level,
    RANK() OVER (ORDER BY xp DESC) AS rank
  FROM users WHERE role = 'student';

-- LMS sync log
CREATE TABLE lms_events (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  source TEXT,           -- 'moodle' | 'canvas'
  event_type TEXT,
  payload JSONB,
  received_at TIMESTAMPTZ DEFAULT now()
);
```

---

## 🔧 Step 3 — Gamification Engine in `db_service.py`

Add these functions to `backend/services/db_service.py`:

```python
# ── XP and Level System ────────────────────────────────────────────────────

XP_REWARDS = {
    "quiz_completed": 20,
    "perfect_score": 50,
    "flashcard_viewed": 2,
    "chat_question": 5,
    "streak_bonus": 10,
    "first_upload": 30,
}

LEVEL_THRESHOLDS = [0, 100, 250, 500, 900, 1400, 2100, 3000, 4200, 6000, 10000]

def compute_level(xp: int) -> int:
    for lvl, threshold in enumerate(LEVEL_THRESHOLDS):
        if xp < threshold:
            return max(1, lvl)
    return len(LEVEL_THRESHOLDS)


def award_xp(user_id: str, action: str) -> dict:
    """Award XP for an action, update level, check streak, return summary."""
    db = get_supabase()
    xp_gain = XP_REWARDS.get(action, 0)
    if xp_gain == 0:
        return {}

    user = db.table("users").select("xp, level, streak_days, last_active") \
        .eq("id", user_id).single().execute().data

    new_xp = (user.get("xp") or 0) + xp_gain

    # Streak logic
    from datetime import date
    today = date.today()
    last = user.get("last_active")
    streak = user.get("streak_days", 0)
    if last:
        delta = (today - date.fromisoformat(str(last))).days
        streak = streak + 1 if delta == 1 else (0 if delta > 1 else streak)
        if delta == 1:
            new_xp += XP_REWARDS["streak_bonus"]
    else:
        streak = 1

    new_level = compute_level(new_xp)
    leveled_up = new_level > (user.get("level") or 1)

    db.table("users").update({
        "xp": new_xp, "level": new_level,
        "streak_days": streak, "last_active": today.isoformat()
    }).eq("id", user_id).execute()

    # Check badge conditions
    _check_and_award_badges(user_id, action, new_xp, streak)

    return {"xp_gained": xp_gain, "new_xp": new_xp,
            "new_level": new_level, "leveled_up": leveled_up, "streak": streak}


def _check_and_award_badges(user_id: str, action: str, xp: int, streak: int):
    db = get_supabase()
    existing = {b["badge_type"] for b in
                db.table("badges").select("badge_type").eq("user_id", user_id).execute().data}

    to_award = []
    if action == "quiz_completed" and "first_quiz" not in existing:
        to_award.append("first_quiz")
    if action == "perfect_score" and "perfect_score" not in existing:
        to_award.append("perfect_score")
    if streak >= 7 and "streak_7" not in existing:
        to_award.append("streak_7")
    if streak >= 30 and "streak_30" not in existing:
        to_award.append("streak_30")
    if xp >= 1000 and "xp_1000" not in existing:
        to_award.append("xp_1000")

    for badge in to_award:
        db.table("badges").insert({"user_id": user_id, "badge_type": badge}).execute()


def get_leaderboard(limit: int = 10) -> list:
    return get_supabase().table("leaderboard").select("*").limit(limit).execute().data


def get_user_badges(user_id: str) -> list:
    return get_supabase().table("badges").select("*").eq("user_id", user_id).execute().data


def get_user_xp_summary(user_id: str) -> dict:
    user = get_supabase().table("users") \
        .select("xp, level, streak_days").eq("id", user_id).single().execute().data
    xp = user.get("xp", 0)
    level = user.get("level", 1)
    next_threshold = LEVEL_THRESHOLDS[min(level, len(LEVEL_THRESHOLDS)-1)]
    prev_threshold = LEVEL_THRESHOLDS[max(0, level-1)]
    progress = round((xp - prev_threshold) / max(1, next_threshold - prev_threshold) * 100)
    return {**user, "next_level_xp": next_threshold,
            "level_progress_pct": min(100, progress)}
```

---

## 🔧 Step 4 — Vision Service (`vision_service.py`)

```python
"""
EduMorph+ — Vision Service (Phase 6)
Accepts an image (diagram, whiteboard, textbook page) and generates
an educational explanation using Groq's vision-capable model.
"""
import base64
import logging
from pathlib import Path
from backend.services.llm_service import get_llm_service

logger = logging.getLogger(__name__)


def encode_image_b64(file_bytes: bytes) -> str:
    return base64.standard_b64encode(file_bytes).decode("utf-8")


async def analyze_image(
    image_bytes: bytes,
    mime_type: str,
    question: str,
    context_chunks: list[str] = None
) -> str:
    """
    Send an image + a question to a vision LLM.
    Falls back to text-only if vision model unavailable.
    """
    llm = get_llm_service()
    b64 = encode_image_b64(image_bytes)

    curriculum_ctx = ("\n\nCurriculum context:\n" + "\n\n".join(context_chunks)
                      if context_chunks else "")

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                },
                {
                    "type": "text",
                    "text": (f"You are an educational AI tutor. Analyze this image and answer the question.\n"
                             f"Question: {question}{curriculum_ctx}\n\n"
                             f"Provide: (1) what the image shows, (2) answer to the question, "
                             f"(3) key educational concepts illustrated.")
                }
            ],
        }
    ]

    # Use llama-4 vision model (upgrade from llama-3.1)
    try:
        response = llm.client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",  # Groq vision model
            messages=messages,
            temperature=0.2,
            max_tokens=1024
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Vision model failed ({e}), falling back to text-only")
        # Text-only fallback
        text_resp = llm.client.chat.completions.create(
            model=llm.settings.llm_model,
            messages=[{"role": "user",
                       "content": f"The student uploaded an image they cannot describe. "
                                  f"Answer this question educationally: {question}"}],
            max_tokens=512
        )
        return text_resp.choices[0].message.content.strip()
```

---

## 🔧 Step 5 — Knowledge Graph (`knowledge_graph.py`)

```python
"""
EduMorph+ — Knowledge Graph
Builds a concept relationship graph from uploaded curriculum chunks.
Enables graph-enhanced retrieval (related concepts get surfaced).
"""
import logging
import re
import networkx as nx
from backend.services.llm_service import get_llm_service
import json

logger = logging.getLogger(__name__)

_graph: nx.DiGraph = nx.DiGraph()


def extract_concept_links(text_chunk: str, existing_concepts: list[str]) -> list[tuple]:
    """Use LLM to extract concept→concept relationships from a text chunk."""
    llm = get_llm_service()
    concepts_str = ", ".join(existing_concepts[:30]) if existing_concepts else "none yet"

    prompt = f"""Extract concept relationships from this educational text.
Known concepts: {concepts_str}

Text:
{text_chunk[:1000]}

Return a JSON array of [source_concept, target_concept, relationship_type]:
[["Newton's Laws", "Inertia", "defines"], ["Friction", "Force", "opposes"]]
Max 5 pairs. Output ONLY the JSON array."""

    try:
        resp = llm.client.chat.completions.create(
            model=llm.settings.llm_model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1, max_tokens=300
        )
        raw = resp.choices[0].message.content.strip()
        match = re.search(r"\[[\s\S]*\]", raw)
        return json.loads(match.group(0)) if match else []
    except Exception:
        return []


def add_chunk_to_graph(chunk_text: str):
    """Add a curriculum chunk's concepts as nodes/edges to the knowledge graph."""
    existing = list(_graph.nodes())
    links = extract_concept_links(chunk_text, existing)
    for link in links:
        if len(link) >= 2:
            src, tgt = link[0], link[1]
            rel = link[2] if len(link) > 2 else "related_to"
            _graph.add_node(src)
            _graph.add_node(tgt)
            _graph.add_edge(src, tgt, relation=rel)


def get_related_concepts(concept: str, depth: int = 2) -> list[str]:
    """Return concepts reachable within `depth` hops from a concept node."""
    if concept not in _graph:
        # Try case-insensitive match
        for node in _graph.nodes():
            if node.lower() == concept.lower():
                concept = node
                break
        else:
            return []
    try:
        related = set()
        for node in nx.ego_graph(_graph, concept, radius=depth).nodes():
            if node != concept:
                related.add(node)
        return list(related)
    except Exception:
        return []


def get_graph_json() -> dict:
    """Return graph as JSON for D3.js visualization."""
    return {
        "nodes": [{"id": n, "label": n} for n in _graph.nodes()],
        "links": [
            {"source": u, "target": v, "relation": d.get("relation", "related_to")}
            for u, v, d in _graph.edges(data=True)
        ]
    }
```

---

## 🔧 Step 6 — Multimodal Router (`backend/routers/multimodal.py`)

```python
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
```

---

## 🔧 Step 7 — LMS Integration Router (`backend/routers/lms.py`)

```python
"""
EduMorph+ — LMS Integration Router
Receives webhooks from Moodle and Canvas to sync quiz results and enrollments.
"""
import logging
import hmac, hashlib
from fastapi import APIRouter, HTTPException, Request, Header
from pydantic import BaseModel
from backend.services import lms_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/lms", tags=["LMS"])


@router.post("/webhook/moodle")
async def moodle_webhook(request: Request, x_moodle_token: str = Header(default="")):
    """Receive Moodle event webhooks (quiz submitted, user enrolled, etc.)"""
    from backend.config import get_settings
    # Simple token auth for LMS webhook security
    if x_moodle_token != get_settings().lms_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook token")
    payload = await request.json()
    result = await lms_service.process_moodle_event(payload)
    return {"status": "processed", "result": result}


@router.post("/webhook/canvas")
async def canvas_webhook(request: Request, x_canvas_token: str = Header(default="")):
    """Receive Canvas LMS event webhooks."""
    from backend.config import get_settings
    if x_canvas_token != get_settings().lms_webhook_secret:
        raise HTTPException(status_code=403, detail="Invalid webhook token")
    payload = await request.json()
    result = await lms_service.process_canvas_event(payload)
    return {"status": "processed", "result": result}


@router.get("/sync-status")
async def sync_status():
    """Return count of LMS events processed."""
    from backend.services.db_service import get_supabase
    events = get_supabase().table("lms_events").select("source", count="exact").execute()
    return {"total_lms_events": events.count}
```

**`backend/services/lms_service.py`:**

```python
"""Process incoming LMS webhook events."""
import logging
from backend.services.db_service import get_supabase, save_quiz_attempt, award_xp

logger = logging.getLogger(__name__)


async def process_moodle_event(payload: dict) -> dict:
    db = get_supabase()
    event_type = payload.get("event", "unknown")
    db.table("lms_events").insert({
        "source": "moodle", "event_type": event_type, "payload": payload
    }).execute()

    if event_type == "quiz_submitted":
        user_id = payload.get("edumorph_user_id", "")
        if user_id:
            save_quiz_attempt(
                user_id=user_id,
                quiz_id=payload.get("quiz_id", "moodle_quiz"),
                topic=payload.get("topic", "General"),
                score=int(payload.get("score_pct", 0)),
                total_questions=payload.get("total_questions", 0),
                incorrect_concepts=[], strong_areas=[], weak_areas=[]
            )
            award_xp(user_id, "quiz_completed")
    return {"event_type": event_type, "processed": True}


async def process_canvas_event(payload: dict) -> dict:
    db = get_supabase()
    event_type = payload.get("event_type", "unknown")
    db.table("lms_events").insert({
        "source": "canvas", "event_type": event_type, "payload": payload
    }).execute()
    # Extend with Canvas-specific logic per event type
    return {"event_type": event_type, "processed": True}
```

Add to `.env`:
```env
LMS_WEBHOOK_SECRET=your-secret-token-shared-with-lms
```

Add to `config.py` Settings:
```python
lms_webhook_secret: str = Field(default="", env="LMS_WEBHOOK_SECRET")
```

---

## 🔧 Step 8 — Register New Routers in `backend/main.py`

```python
from backend.routers import (
    documents, qa, quiz, flashcards,
    teacher, analytics, auth, intelligence,
    multimodal, lms   # ← add these two
)
# ...
app.include_router(multimodal.router)
app.include_router(lms.router)
```

Also wire the knowledge graph on document upload. In `backend/routers/documents.py`, after `vector_store.add_document(...)`:

```python
# Build knowledge graph from new chunks (Phase 6)
try:
    from backend.services.knowledge_graph import add_chunk_to_graph
    for chunk in chunks:
        add_chunk_to_graph(chunk["text"])
except Exception as kg_err:
    logger.warning(f"Knowledge graph update skipped: {kg_err}")
```

---

## 🔧 Step 9 — Full i18n Implementation

### 9a — Create translation files

**`frontend/src/i18n/en.json`** (partial — add all UI strings):
```json
{
  "welcome": "Welcome to EduMorph+",
  "create_workspace": "Create new topic workspace",
  "upload_documents": "Upload Documents",
  "ai_tutor": "AI Tutor",
  "flashcards": "Flashcards",
  "quizzes": "Quizzes",
  "progress": "Progress",
  "generate": "Generate",
  "download": "Download",
  "student_mode": "Student",
  "teacher_mode": "Teacher",
  "ask_question": "Ask a question...",
  "no_documents": "No documents uploaded yet"
}
```

**`frontend/src/i18n/hi.json`:**
```json
{
  "welcome": "EduMorph+ में आपका स्वागत है",
  "create_workspace": "नया विषय कार्यक्षेत्र बनाएं",
  "upload_documents": "दस्तावेज़ अपलोड करें",
  "ai_tutor": "AI ट्यूटर",
  "flashcards": "फ्लैशकार्ड",
  "quizzes": "क्विज़",
  "progress": "प्रगति",
  "generate": "बनाएं",
  "download": "डाउनलोड",
  "student_mode": "छात्र",
  "teacher_mode": "शिक्षक",
  "ask_question": "प्रश्न पूछें...",
  "no_documents": "अभी तक कोई दस्तावेज़ अपलोड नहीं हुआ"
}
```

Create similar files for `mr.json` (Marathi) and `ta.json` (Tamil) with the same keys.

### 9b — Create `frontend/src/hooks/useTranslation.js`

```javascript
import { useState, useCallback } from 'react';
import en from '../i18n/en.json';
import hi from '../i18n/hi.json';
import mr from '../i18n/mr.json';
import ta from '../i18n/ta.json';

const TRANSLATIONS = { English: en, हिंदी: hi, मराठी: mr, தமிழ்: ta };

export function useTranslation(language = 'English') {
    const t = useCallback(
        (key) => TRANSLATIONS[language]?.[key] || TRANSLATIONS['English'][key] || key,
        [language]
    );
    return { t };
}
```

### 9c — Wire into `App.jsx`

```jsx
// Add state in App():
const [language, setLanguage] = useState('English');
const { t } = useTranslation(language);

// Replace existing language switcher onClick with:
onClick={() => {
    const langs = ['English', 'हिंदी', 'मराठी', 'தமிழ்'];
    const idx = langs.indexOf(language);
    setLanguage(langs[(idx + 1) % langs.length]);
}}

// Replace hardcoded strings with t('key'):
// e.g. "AI Tutor" → {t('ai_tutor')}
// e.g. "Upload Documents" → {t('upload_documents')}
```

---

## 🔧 Step 10 — Frontend: `GamificationBar.jsx`

```jsx
import { useEffect, useState } from 'react';

const BADGE_META = {
    first_quiz:    { emoji: '🎯', label: 'First Quiz!' },
    perfect_score: { emoji: '💯', label: 'Perfect Score' },
    streak_7:      { emoji: '🔥', label: '7-Day Streak' },
    streak_30:     { emoji: '⚡', label: '30-Day Streak' },
    xp_1000:       { emoji: '🏆', label: '1000 XP' },
};

export default function GamificationBar({ userId }) {
    const [xpData, setXpData] = useState(null);
    const [badges, setBadges] = useState([]);

    useEffect(() => {
        if (!userId) return;
        Promise.all([
            fetch(`/api/gamification/xp/${userId}`).then(r => r.json()),
            fetch(`/api/gamification/badges/${userId}`).then(r => r.json()),
        ]).then(([xp, b]) => {
            setXpData(xp);
            setBadges(b.badges || []);
        }).catch(() => {});
    }, [userId]);

    if (!xpData) return null;

    return (
        <div className="flex items-center space-x-3 px-4 py-2 bg-gradient-to-r from-purple-50 to-blue-50 border-b border-purple-100">
            {/* Level badge */}
            <div className="flex items-center space-x-1.5 bg-purple-600 text-white px-2.5 py-1 rounded-full text-xs font-bold">
                <span>Lv.{xpData.level}</span>
            </div>

            {/* XP bar */}
            <div className="flex-1 max-w-[200px]">
                <div className="flex justify-between text-xs text-purple-700 mb-0.5">
                    <span>{xpData.xp} XP</span>
                    <span>→ {xpData.next_level_xp} XP</span>
                </div>
                <div className="w-full bg-purple-100 rounded-full h-2">
                    <div className="bg-gradient-to-r from-purple-500 to-blue-500 h-2 rounded-full transition-all duration-700"
                         style={{ width: `${xpData.level_progress_pct}%` }} />
                </div>
            </div>

            {/* Streak */}
            {xpData.streak_days > 0 && (
                <div className="flex items-center space-x-1 text-orange-600 text-xs font-bold">
                    <span>🔥</span><span>{xpData.streak_days}d</span>
                </div>
            )}

            {/* Recent badges */}
            <div className="flex space-x-1">
                {badges.slice(-3).map((b, i) => (
                    <span key={i} title={BADGE_META[b.badge_type]?.label || b.badge_type}
                          className="text-base cursor-help">
                        {BADGE_META[b.badge_type]?.emoji || '🏅'}
                    </span>
                ))}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 11 — Frontend: `Leaderboard.jsx`

```jsx
import { useState, useEffect } from 'react';

const RANK_STYLES = ['🥇', '🥈', '🥉'];

export default function Leaderboard({ currentUserId }) {
    const [board, setBoard] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch('/api/gamification/leaderboard')
            .then(r => r.json())
            .then(d => setBoard(d.leaderboard || []))
            .catch(() => {})
            .finally(() => setLoading(false));
    }, []);

    if (loading) return <div className="animate-pulse text-gray-400 text-sm p-4">Loading leaderboard…</div>;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">🏆 Class Leaderboard</h3>
            <div className="space-y-2">
                {board.map((entry, i) => {
                    const isMe = entry.id === currentUserId;
                    return (
                        <div key={entry.id}
                             className={`flex items-center space-x-3 p-3 rounded-xl transition-colors
                               ${isMe ? 'bg-purple-50 border border-purple-200' : 'bg-gray-50'}`}>
                            <span className="text-lg w-8 text-center">
                                {i < 3 ? RANK_STYLES[i] : `#${entry.rank}`}
                            </span>
                            <div className="flex-1">
                                <p className="font-semibold text-sm text-gray-800">
                                    {isMe ? `${entry.name} (You)` : `Student ${i + 1}`}
                                </p>
                                <p className="text-xs text-gray-400">Level {entry.level}</p>
                            </div>
                            <span className="font-bold text-purple-600 text-sm">{entry.xp} XP</span>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 12 — Frontend: `KnowledgeGraphViewer.jsx`

```jsx
import { useEffect, useRef, useState } from 'react';
import * as d3 from 'd3';

export default function KnowledgeGraphViewer() {
    const svgRef = useRef(null);
    const [graphData, setGraphData] = useState(null);

    useEffect(() => {
        fetch('/api/multimodal/knowledge-graph')
            .then(r => r.json())
            .then(setGraphData)
            .catch(console.error);
    }, []);

    useEffect(() => {
        if (!graphData || !svgRef.current) return;
        const { nodes, links } = graphData;
        if (!nodes.length) return;

        const svg = d3.select(svgRef.current);
        const W = svgRef.current.clientWidth || 700;
        const H = 420;
        svg.selectAll("*").remove();
        svg.attr("viewBox", `0 0 ${W} ${H}`);

        const simulation = d3.forceSimulation(nodes)
            .force("link", d3.forceLink(links).id(d => d.id).distance(100))
            .force("charge", d3.forceManyBody().strength(-200))
            .force("center", d3.forceCenter(W / 2, H / 2));

        const link = svg.append("g").selectAll("line")
            .data(links).enter().append("line")
            .attr("stroke", "#c4b5fd").attr("stroke-width", 1.5);

        const node = svg.append("g").selectAll("circle")
            .data(nodes).enter().append("circle")
            .attr("r", 22).attr("fill", "#7c3aed").attr("stroke", "#fff").attr("stroke-width", 2)
            .call(d3.drag()
                .on("start", (e, d) => { if (!e.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
                .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
                .on("end", (e, d) => { if (!e.active) simulation.alphaTarget(0); d.fx = null; d.fy = null; })
            );

        const label = svg.append("g").selectAll("text")
            .data(nodes).enter().append("text")
            .text(d => d.label.length > 12 ? d.label.slice(0, 11) + "…" : d.label)
            .attr("font-size", 10).attr("fill", "#fff").attr("text-anchor", "middle")
            .attr("dominant-baseline", "middle").style("pointer-events", "none");

        simulation.on("tick", () => {
            link.attr("x1", d => d.source.x).attr("y1", d => d.source.y)
                .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
            node.attr("cx", d => d.x).attr("cy", d => d.y);
            label.attr("x", d => d.x).attr("y", d => d.y);
        });
    }, [graphData]);

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-2">🕸️ Knowledge Graph</h3>
            <p className="text-xs text-gray-400 mb-3">Drag nodes to explore concept relationships</p>
            {(!graphData || !graphData.nodes.length)
                ? <p className="text-gray-400 text-sm text-center py-8">Upload documents to build the knowledge graph.</p>
                : <svg ref={svgRef} className="w-full rounded-lg bg-gray-50" height="420" />
            }
        </div>
    );
}
```

---

## 🔧 Step 13 — Gamification API Router

Create `backend/routers/gamification.py`:

```python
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
```

Register in `main.py`:
```python
from backend.routers import ... , gamification, multimodal, lms
app.include_router(gamification.router)
```

---

## 🔧 Step 14 — PWA Setup

### 14a — `frontend/public/manifest.json`

```json
{
  "name": "EduMorph+",
  "short_name": "EduMorph",
  "description": "AI-Powered Dual-Agent Learning Ecosystem",
  "start_url": "/",
  "display": "standalone",
  "background_color": "#ffffff",
  "theme_color": "#7c3aed",
  "orientation": "portrait-primary",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png" }
  ]
}
```

### 14b — `frontend/public/sw.js` (basic cache-first service worker)

```javascript
const CACHE_NAME = 'edumorph-v1';
const STATIC_ASSETS = ['/', '/index.html', '/src/index.css'];

self.addEventListener('install', e => {
    e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(STATIC_ASSETS)));
});

self.addEventListener('fetch', e => {
    // Cache-first for GET requests; network-only for API calls
    if (e.request.url.includes('/api/')) return;
    e.respondWith(
        caches.match(e.request).then(cached => cached || fetch(e.request))
    );
});
```

### 14c — Register service worker in `frontend/src/main.jsx`

```jsx
// Add at the bottom of main.jsx, after ReactDOM.createRoot(...):
if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js')
            .then(r => console.log('SW registered:', r.scope))
            .catch(e => console.warn('SW registration failed:', e));
    });
}
```

### 14d — Add PWA meta tags to `frontend/index.html`

```html
<!-- Add inside <head>: -->
<link rel="manifest" href="/manifest.json" />
<meta name="theme-color" content="#7c3aed" />
<meta name="apple-mobile-web-app-capable" content="yes" />
<meta name="apple-mobile-web-app-status-bar-style" content="default" />
<link rel="apple-touch-icon" href="/icon-192.png" />
```

---

## ✅ Step 15 — Verification

### 15a — Backend tests

```powershell
# Restart backend
python -m uvicorn backend.main:app --reload --port 8000

# Test gamification
curl http://localhost:8000/gamification/leaderboard
curl http://localhost:8000/gamification/xp/<user-uuid>

# Test knowledge graph (after uploading a doc)
curl http://localhost:8000/multimodal/knowledge-graph

# Test LMS endpoint (simulate webhook)
curl -X POST http://localhost:8000/lms/webhook/moodle ^
  -H "x-moodle-token: your-secret" ^
  -H "Content-Type: application/json" ^
  -d "{\"event\":\"quiz_submitted\",\"score_pct\":78,\"topic\":\"Forces\"}"

# Test image Q&A (requires a PNG file)
curl -X POST http://localhost:8000/multimodal/ask-image ^
  -F "question=What does this diagram show?" ^
  -F "file=@test_diagram.png"
```

### 15b — Frontend visual checks

1. **GamificationBar** — appears below the header with XP, level, streak
2. **Language switcher** — actually translates UI strings (not just cycles label)
3. **KnowledgeGraphViewer** — D3 graph renders after uploading documents
4. **Leaderboard** — shows class rankings with anonymized names (except "You")
5. **PWA** — Chrome shows "Install EduMorph+" prompt in address bar

---

## 📁 Final File Structure After Phase 6

```
backend/
├── routers/
│   ├── multimodal.py              ← NEW
│   ├── lms.py                     ← NEW
│   └── gamification.py            ← NEW
├── services/
│   ├── vision_service.py          ← NEW
│   ├── knowledge_graph.py         ← NEW
│   ├── lms_service.py             ← NEW
│   └── db_service.py              ← MODIFIED (XP, badges, leaderboard)
├── config.py                      ← MODIFIED (lms_webhook_secret)
└── main.py                        ← MODIFIED

frontend/
├── public/
│   ├── manifest.json              ← NEW
│   ├── sw.js                      ← NEW
│   ├── icon-192.png               ← NEW (generate or add manually)
│   └── icon-512.png               ← NEW
├── src/
│   ├── i18n/
│   │   ├── en.json                ← NEW
│   │   ├── hi.json                ← NEW
│   │   ├── mr.json                ← NEW
│   │   └── ta.json                ← NEW
│   ├── hooks/
│   │   └── useTranslation.js     ← NEW
│   ├── components/
│   │   ├── GamificationBar.jsx    ← NEW
│   │   ├── Leaderboard.jsx        ← NEW
│   │   ├── KnowledgeGraphViewer.jsx ← NEW
│   │   └── ImageUploadChat.jsx    ← NEW
│   ├── main.jsx                   ← MODIFIED (PWA SW registration)
│   ├── App.jsx                    ← MODIFIED (i18n, leaderboard route)
│   └── index.html                 ← MODIFIED (PWA meta tags)
```

---

## ⚡ Quick-Start Order

```
1.  pip install networkx Pillow httpx (Step 1)
2.  cd frontend && npm install d3 (Step 1)
3.  Add lms_events + badges + XP columns to Supabase (Step 2)
4.  Add gamification functions to db_service.py (Step 3)
5.  Create vision_service.py (Step 4)
6.  Create knowledge_graph.py (Step 5)
7.  Create routers/multimodal.py (Step 6)
8.  Create services/lms_service.py + routers/lms.py (Step 7)
9.  Register routers in main.py + wire KG into document upload (Step 8)
10. Create i18n JSON files (en/hi/mr/ta) (Step 9a)
11. Create useTranslation.js hook (Step 9b)
12. Wire useTranslation into App.jsx language switcher (Step 9c)
13. Create GamificationBar.jsx (Step 10)
14. Create Leaderboard.jsx (Step 11)
15. Create KnowledgeGraphViewer.jsx (Step 12)
16. Create routers/gamification.py + register (Step 13)
17. Create manifest.json + sw.js + icons (Step 14)
18. Add PWA meta tags to index.html (Step 14d)
19. Register SW in main.jsx (Step 14c)
20. Run full verification (Step 15)
```

> **Phase 6 Summary — What it adds:**
> - 🖼️ **Multimodal:** Upload diagrams/images → AI explains them with curriculum context
> - 🌐 **Full i18n:** UI actually translates (not just label-cycling)
> - 🎮 **Gamification:** XP, levels, streaks, badges, leaderboard
> - 🕸️ **Knowledge Graph:** D3.js interactive concept map built from uploaded docs
> - 🎓 **LMS:** Moodle + Canvas webhook receivers sync quiz data automatically
> - 📱 **PWA:** Installable mobile app with offline shell caching
