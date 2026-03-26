# Phase 2 — Teacher / Dual-Agent Implementation Plan

> **Goal:** Add a Teacher Agent interface to EduMorph+ alongside the existing Student view.
> This document contains every file change, code snippet, and step needed for a complete Phase 2 implementation.
> **Do not skip steps — each builds on the previous.**

---

## 📋 Prerequisites Checklist

Before starting:
- [ ] Phase 1 backend running: `python -m uvicorn backend.main:app --reload --port 8000`
- [ ] Phase 1 frontend running: `cd frontend && npm run dev`
- [ ] `GROQ_API_KEY` is set in `.env`
- [ ] Install new frontend dependency: `cd frontend && npm install @tanstack/react-table`

---

## 🗂️ Files to Create / Modify (Overview)

### New Files
| Path | Description |
|---|---|
| `frontend/src/context/AppContext.jsx` | Global state (isTeacherMode, mock students, alerts) |
| `frontend/src/components/TeacherDashboard.jsx` | Main teacher analytics hub |
| `frontend/src/components/TeacherDashboard.css` | Styles for teacher dashboard |
| `frontend/src/components/ClassroomHeatmap.jsx` | Students × Topics mastery matrix |
| `frontend/src/components/AlertPanel.jsx` | Floating alert notifications |
| `frontend/src/components/SyllabusCoverageTracker.jsx` | Topics tested vs uploaded chart |
| `frontend/src/components/DeployQuizModal.jsx` | Modal to deploy quiz to students |
| `frontend/src/components/RemedialWorksheetPanel.jsx` | 1-click remedial worksheet generator |
| `backend/routers/teacher.py` | New teacher API router |
| `backend/services/teacher_service.py` | LLM + mock data logic for teacher features |
| `backend/data/mock_students.json` | Mock student performance data (no DB needed yet) |

### Modified Files
| Path | What Changes |
|---|---|
| `frontend/src/main.jsx` | Wrap `<App>` in `<AppProvider>` |
| `frontend/src/App.jsx` | Add toggle switch, teacher mode routing, import TeacherDashboard |
| `frontend/src/components/Sidebar.jsx` | Show teacher sections when in teacher mode |
| `frontend/src/api/ragApi.js` | Add teacher API call functions |
| `backend/main.py` | Register new `teacher` router |

---

## 📦 Step 1 — Install Frontend Dependency

```powershell
# Run from: b:\Project\Edu\EduMorph-RAG-main\frontend
npm install @tanstack/react-table
```

---

## 🔧 Step 2 — Backend: Mock Student Data

Create the file `backend/data/mock_students.json`. This avoids needing a database for Phase 2.

**File: `backend/data/mock_students.json`**
```json
{
  "students": [
    {
      "id": "s001",
      "name": "Aarav Shah",
      "quiz_attempts": [
        { "topic": "Newton's Laws", "score": 85, "incorrect": [] },
        { "topic": "Kinetic Friction", "score": 40, "incorrect": ["Static vs Kinetic", "Coefficient formula"] }
      ],
      "engagement": { "flashcards_viewed": 12, "chat_questions": 5, "quizzes_taken": 2 }
    },
    {
      "id": "s002",
      "name": "Priya Verma",
      "quiz_attempts": [
        { "topic": "Newton's Laws", "score": 90, "incorrect": [] },
        { "topic": "Kinetic Friction", "score": 35, "incorrect": ["Normal force", "Coefficient formula"] }
      ],
      "engagement": { "flashcards_viewed": 20, "chat_questions": 8, "quizzes_taken": 2 }
    },
    {
      "id": "s003",
      "name": "Rohan Patel",
      "quiz_attempts": [
        { "topic": "Newton's Laws", "score": 55, "incorrect": ["Inertia definition"] },
        { "topic": "Kinetic Friction", "score": 30, "incorrect": ["All concepts"] }
      ],
      "engagement": { "flashcards_viewed": 3, "chat_questions": 1, "quizzes_taken": 2 }
    },
    {
      "id": "s004",
      "name": "Sneha Iyer",
      "quiz_attempts": [
        { "topic": "Newton's Laws", "score": 95, "incorrect": [] },
        { "topic": "Kinetic Friction", "score": 78, "incorrect": ["Angle derivation"] }
      ],
      "engagement": { "flashcards_viewed": 25, "chat_questions": 12, "quizzes_taken": 2 }
    },
    {
      "id": "s005",
      "name": "Karan Mehta",
      "quiz_attempts": [
        { "topic": "Newton's Laws", "score": 60, "incorrect": ["Third law examples"] },
        { "topic": "Kinetic Friction", "score": 45, "incorrect": ["Coefficient formula"] }
      ],
      "engagement": { "flashcards_viewed": 0, "chat_questions": 0, "quizzes_taken": 2 }
    }
  ],
  "topics": ["Newton's Laws", "Kinetic Friction", "Thermodynamics", "Waves", "Optics"]
}
```

---

## 🔧 Step 3 — Backend: Teacher Service

Create `backend/services/teacher_service.py`:

```python
"""
EduMorph+ - Teacher Service
Handles remedial generation, quiz deployment, and classroom analytics.
"""

import json
import logging
from pathlib import Path
from typing import Any

from backend.services.llm_service import get_llm_service
from backend.services.vector_store import get_vector_store

logger = logging.getLogger(__name__)

MOCK_DATA_PATH = Path(__file__).parent.parent / "data" / "mock_students.json"


def get_mock_data() -> dict:
    """Load mock student data from JSON file."""
    with open(MOCK_DATA_PATH, "r") as f:
        return json.load(f)


def compute_class_heatmap() -> list[dict]:
    """
    Calculate mastery scores per student per topic.
    Returns a list of {student_name, topic, score, status} rows.
    """
    data = get_mock_data()
    rows = []
    for student in data["students"]:
        scores_by_topic = {
            attempt["topic"]: attempt["score"]
            for attempt in student["quiz_attempts"]
        }
        for topic in data["topics"]:
            score = scores_by_topic.get(topic, None)
            if score is None:
                status = "untested"
            elif score >= 75:
                status = "green"
            elif score >= 50:
                status = "yellow"
            else:
                status = "red"
            rows.append({
                "student_id": student["id"],
                "student_name": student["name"],
                "topic": topic,
                "score": score,
                "status": status
            })
    return rows


def compute_alerts() -> list[dict]:
    """
    Detect struggling clusters (topics where >50% of students score <60).
    Returns list of alert dicts.
    """
    data = get_mock_data()
    topic_scores: dict[str, list[int]] = {}

    for student in data["students"]:
        for attempt in student["quiz_attempts"]:
            topic = attempt["topic"]
            topic_scores.setdefault(topic, []).append(attempt["score"])

    alerts = []
    for topic, scores in topic_scores.items():
        failing = [s for s in scores if s < 60]
        pct = round(len(failing) / len(scores) * 100)
        if pct > 50:
            alerts.append({
                "topic": topic,
                "failing_pct": pct,
                "failing_count": len(failing),
                "total_students": len(scores),
                "severity": "high" if pct > 70 else "medium",
                "message": f"{pct}% of students scored below 60 on '{topic}'"
            })
    return alerts


def compute_coverage(uploaded_topics: list[str], tested_topics: list[str]) -> dict:
    """Compare uploaded syllabus topics vs actually tested topics."""
    tested_set = set(tested_topics)
    uploaded_set = set(uploaded_topics)
    covered = tested_set & uploaded_set
    return {
        "total_uploaded": len(uploaded_set),
        "total_tested": len(covered),
        "untested": list(uploaded_set - tested_set),
        "coverage_pct": round(len(covered) / len(uploaded_set) * 100) if uploaded_set else 0
    }


async def generate_remedial_worksheet(topic: str, failing_concepts: list[str]) -> str:
    """
    Calls Groq LLM to generate a targeted remedial worksheet for a topic.
    Falls back to vector store context if available.
    """
    llm_service = get_llm_service()
    vector_store = get_vector_store()

    # Try to get relevant context from uploaded documents
    context_chunks = []
    if vector_store.has_documents():
        results = vector_store.query(topic, n_results=5)
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        for doc, meta in zip(docs, metas):
            context_chunks.append({"content": doc, "metadata": meta})

    concepts_text = "\n".join(f"- {c}" for c in failing_concepts) if failing_concepts else f"- Core concepts of {topic}"

    if context_chunks:
        ctx = "\n\n---\n\n".join(
            f"[{c['metadata'].get('filename','Source')}]\n{c['content']}"
            for c in context_chunks
        )
        user_msg = f"""You are creating a remedial worksheet for students who failed the topic: '{topic}'.

Struggling concepts identified:
{concepts_text}

Curriculum context:
{ctx}

Generate a structured, student-friendly remedial worksheet in Markdown. Include:
1. A brief re-explanation of each struggling concept (simple language)
2. 2-3 worked examples per concept
3. 3-5 practice questions with answer hints
4. A quick-reference summary box

Output only the worksheet content in Markdown."""
    else:
        user_msg = f"""Generate a remedial worksheet for students who failed '{topic}'.
Struggling concepts:
{concepts_text}

Include: re-explanation, worked examples, practice questions with hints, summary box. Output Markdown only."""

    system_msg = "You are an expert educational content creator. Generate clear, student-friendly remedial content in Markdown."

    client = llm_service.client
    response = client.chat.completions.create(
        model=llm_service.settings.llm_model,
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg}
        ],
        temperature=0.4,
        max_tokens=2048,
    )
    return response.choices[0].message.content.strip()


# Singleton mock deployed quizzes store (in-memory for Phase 2, replace with DB in Phase 3)
_deployed_quizzes: list[dict] = []
_shared_worksheets: list[dict] = []


def deploy_quiz(quiz_data: dict, student_ids: list[str]) -> dict:
    """Store a deployed quiz for given students."""
    import uuid, datetime
    record = {
        "deployment_id": str(uuid.uuid4())[:8],
        "quiz": quiz_data,
        "student_ids": student_ids,
        "deployed_at": datetime.datetime.utcnow().isoformat()
    }
    _deployed_quizzes.append(record)
    logger.info(f"Deployed quiz to {len(student_ids)} students: {[s for s in student_ids]}")
    return record


def share_worksheet(worksheet_markdown: str, topic: str, student_ids: list[str]) -> dict:
    """Store a shared worksheet for given students."""
    import uuid, datetime
    record = {
        "worksheet_id": str(uuid.uuid4())[:8],
        "topic": topic,
        "content_markdown": worksheet_markdown,
        "student_ids": student_ids,
        "shared_at": datetime.datetime.utcnow().isoformat()
    }
    _shared_worksheets.append(record)
    return record
```

---

## 🔧 Step 4 — Backend: Teacher Router

Create `backend/routers/teacher.py`:

```python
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
        rows = teacher_service.compute_heatmap()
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
```

---

## 🔧 Step 5 — Backend: Register Router in `main.py`

Edit `backend/main.py` — add 2 lines:

```python
# Line 13 — add to existing imports:
from backend.routers import documents, qa, quiz, flashcards, teacher   # ← add "teacher"

# Line 103 — add after existing include_router calls:
app.include_router(teacher.router)   # ← add this line
```

Also create the data directory (needed for `mock_students.json`):

```powershell
# Run from: b:\Project\Edu\EduMorph-RAG-main
mkdir backend\data
```

---

## 🔧 Step 6 — Frontend: Global App Context

Create `frontend/src/context/AppContext.jsx`:

```jsx
import { createContext, useContext, useState } from 'react';

const AppContext = createContext(null);

export function AppProvider({ children }) {
    const [isTeacherMode, setIsTeacherMode] = useState(false);
    const [teacherAlerts, setTeacherAlerts] = useState([]);
    const [activeAlert, setActiveAlert] = useState(null); // alert driving remedial panel

    return (
        <AppContext.Provider value={{
            isTeacherMode, setIsTeacherMode,
            teacherAlerts, setTeacherAlerts,
            activeAlert, setActiveAlert,
        }}>
            {children}
        </AppContext.Provider>
    );
}

export function useAppContext() {
    const ctx = useContext(AppContext);
    if (!ctx) throw new Error('useAppContext must be used inside AppProvider');
    return ctx;
}
```

---

## 🔧 Step 7 — Frontend: Wrap App in Provider

Edit `frontend/src/main.jsx`:

```jsx
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
import { AppProvider } from './context/AppContext.jsx'   // ← add
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <AppProvider>          {/* ← wrap */}
      <App />
    </AppProvider>         {/* ← wrap */}
  </React.StrictMode>,
)
```

---

## 🔧 Step 8 — Frontend: Teacher/Student Toggle in `App.jsx`

### 8a — Import context and TeacherDashboard at the top of `App.jsx`:

```jsx
// Add to existing imports at top of App.jsx:
import { useAppContext } from './context/AppContext';
import TeacherDashboard from './components/TeacherDashboard';
```

### 8b — Destructure context inside the `App()` function (after existing useState lines):

```jsx
const { isTeacherMode, setIsTeacherMode } = useAppContext();
```

### 8c — Add the animated toggle switch to the header JSX

Find the header section (around line 372 in `App.jsx`). Inside the `<div className="flex items-center space-x-4">` (right side of the header, before the language switcher button), insert:

```jsx
{/* Student / Teacher Mode Toggle */}
<div className="flex items-center space-x-2 bg-gray-100 rounded-full p-1">
    <button
        onClick={() => setIsTeacherMode(false)}
        className={`px-3 py-1 rounded-full text-xs font-semibold transition-all duration-300 ${
            !isTeacherMode
                ? 'bg-white shadow text-blue-600'
                : 'text-gray-500 hover:text-gray-700'
        }`}
    >
        🎓 Student
    </button>
    <button
        onClick={() => setIsTeacherMode(true)}
        className={`px-3 py-1 rounded-full text-xs font-semibold transition-all duration-300 ${
            isTeacherMode
                ? 'bg-white shadow text-purple-600'
                : 'text-gray-500 hover:text-gray-700'
        }`}
    >
        🏫 Teacher
    </button>
</div>
```

### 8d — Add Teacher view to `renderMainContent()`:

At the very top of the `switch(view)` in `renderMainContent()`, add a teacher mode override:

```jsx
const renderMainContent = () => {
    // Teacher mode override — always show TeacherDashboard regardless of view
    if (isTeacherMode) {
        return (
            <TeacherDashboard
                coaches={coaches}
                documents={documents}
            />
        );
    }

    switch (view) {
        // ... existing cases unchanged ...
    }
};
```

---

## 🔧 Step 9 — Frontend: API Functions in `ragApi.js`

Add these functions to the end of `frontend/src/api/ragApi.js`:

```javascript
const BASE_URL = '/api';

// ── Teacher API ───────────────────────────────────────────────────────────

export async function getClassHeatmap() {
    const res = await fetch(`${BASE_URL}/teacher/heatmap`);
    if (!res.ok) throw new Error('Failed to fetch heatmap');
    return res.json();
}

export async function getTeacherAlerts() {
    const res = await fetch(`${BASE_URL}/teacher/alerts`);
    if (!res.ok) throw new Error('Failed to fetch alerts');
    return res.json();
}

export async function getSyllabusCoverage(uploadedTopics, testedTopics) {
    const res = await fetch(`${BASE_URL}/teacher/coverage`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ uploaded_topics: uploadedTopics, tested_topics: testedTopics }),
    });
    if (!res.ok) throw new Error('Failed to fetch coverage');
    return res.json();
}

export async function generateRemedialWorksheet(topic, failingConcepts = []) {
    const res = await fetch(`${BASE_URL}/teacher/generate-remedial`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, failing_concepts: failingConcepts }),
    });
    if (!res.ok) throw new Error('Failed to generate remedial worksheet');
    return res.json();
}

export async function deployQuiz(quizData, studentIds) {
    const res = await fetch(`${BASE_URL}/teacher/deploy-quiz`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ quiz_data: quizData, student_ids: studentIds }),
    });
    if (!res.ok) throw new Error('Failed to deploy quiz');
    return res.json();
}

export async function shareWorksheet(worksheetMarkdown, topic, studentIds) {
    const res = await fetch(`${BASE_URL}/teacher/share-worksheet`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ worksheet_markdown: worksheetMarkdown, topic, student_ids: studentIds }),
    });
    if (!res.ok) throw new Error('Failed to share worksheet');
    return res.json();
}

export async function getStudents() {
    const res = await fetch(`${BASE_URL}/teacher/students`);
    if (!res.ok) throw new Error('Failed to fetch students');
    return res.json();
}
```

---

## 🔧 Step 10 — Frontend: AlertPanel Component

Create `frontend/src/components/AlertPanel.jsx`:

```jsx
import { useState } from 'react';
import { AlertTriangle, ChevronDown, ChevronUp, Zap } from 'lucide-react';
import { useAppContext } from '../context/AppContext';

export default function AlertPanel({ alerts, onGenerateRemedial }) {
    const [expanded, setExpanded] = useState(true);
    const { setActiveAlert } = useAppContext();

    if (!alerts || alerts.length === 0) {
        return (
            <div className="bg-green-50 border border-green-200 rounded-xl p-4 flex items-center space-x-3">
                <span className="text-green-500 text-2xl">✅</span>
                <div>
                    <p className="font-semibold text-green-800">All Clear!</p>
                    <p className="text-sm text-green-600">No struggling topic clusters detected.</p>
                </div>
            </div>
        );
    }

    return (
        <div className="bg-red-50 border border-red-200 rounded-xl overflow-hidden">
            {/* Header */}
            <button
                onClick={() => setExpanded(!expanded)}
                className="w-full flex items-center justify-between px-5 py-3 bg-red-100 hover:bg-red-200 transition-colors"
            >
                <div className="flex items-center space-x-2">
                    <AlertTriangle size={18} className="text-red-600" />
                    <span className="font-bold text-red-800">
                        {alerts.length} AI Alert{alerts.length > 1 ? 's' : ''} — Struggling Clusters Detected
                    </span>
                </div>
                {expanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>

            {/* Alert Cards */}
            {expanded && (
                <div className="divide-y divide-red-100">
                    {alerts.map((alert, i) => (
                        <div key={i} className="px-5 py-4">
                            <div className="flex items-start justify-between gap-4">
                                <div>
                                    <div className="flex items-center space-x-2 mb-1">
                                        <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-bold ${
                                            alert.severity === 'high'
                                                ? 'bg-red-200 text-red-800'
                                                : 'bg-yellow-200 text-yellow-800'
                                        }`}>
                                            {alert.severity === 'high' ? '🔴 HIGH' : '🟡 MEDIUM'}
                                        </span>
                                        <span className="font-semibold text-gray-800">{alert.topic}</span>
                                    </div>
                                    <p className="text-sm text-gray-600">{alert.message}</p>
                                    <p className="text-xs text-gray-400 mt-1">
                                        {alert.failing_count} of {alert.total_students} students below 60%
                                    </p>
                                </div>

                                {/* Glowing CTA Button */}
                                <button
                                    onClick={() => {
                                        setActiveAlert(alert);
                                        onGenerateRemedial(alert);
                                    }}
                                    className="flex-shrink-0 flex items-center space-x-1 px-4 py-2 rounded-lg text-sm font-bold text-white
                                               bg-gradient-to-r from-purple-600 to-red-500
                                               shadow-lg shadow-purple-300
                                               animate-pulse hover:animate-none hover:shadow-xl
                                               transition-all duration-200"
                                >
                                    <Zap size={14} />
                                    <span>Generate Remedial</span>
                                </button>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
```

---

## 🔧 Step 11 — Frontend: ClassroomHeatmap Component

Create `frontend/src/components/ClassroomHeatmap.jsx`:

```jsx
import { useMemo } from 'react';

const STATUS_COLORS = {
    green:    'bg-green-500 text-white',
    yellow:   'bg-yellow-400 text-gray-900',
    red:      'bg-red-500 text-white',
    untested: 'bg-gray-100 text-gray-400',
};

const STATUS_LABELS = {
    green:    '≥75%',
    yellow:   '50–74%',
    red:      '<50%',
    untested: 'N/A',
};

export default function ClassroomHeatmap({ rows, topics, studentCount }) {
    // Build a map: student_name -> { topic -> row }
    const grid = useMemo(() => {
        const map = {};
        rows.forEach(row => {
            if (!map[row.student_name]) map[row.student_name] = {};
            map[row.student_name][row.topic] = row;
        });
        return map;
    }, [rows]);

    const studentNames = Object.keys(grid);

    return (
        <div className="overflow-x-auto rounded-xl border border-gray-200">
            <table className="min-w-full border-collapse text-sm">
                <thead>
                    <tr className="bg-gray-50">
                        <th className="sticky left-0 bg-gray-50 px-4 py-3 text-left font-semibold text-gray-700 border-b border-r border-gray-200 min-w-[140px]">
                            Student
                        </th>
                        {topics.map(topic => (
                            <th key={topic} className="px-3 py-3 text-center font-semibold text-gray-700 border-b border-gray-200 min-w-[110px] whitespace-nowrap">
                                {topic}
                            </th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {studentNames.map((name, rowIdx) => (
                        <tr key={name} className={rowIdx % 2 === 0 ? 'bg-white' : 'bg-gray-50/50'}>
                            <td className="sticky left-0 px-4 py-2.5 font-medium text-gray-800 border-r border-gray-200 bg-inherit whitespace-nowrap">
                                {name}
                            </td>
                            {topics.map(topic => {
                                const cell = grid[name]?.[topic];
                                const status = cell?.status || 'untested';
                                return (
                                    <td key={topic} className="px-3 py-2 text-center">
                                        <span className={`inline-block px-2.5 py-1 rounded-lg text-xs font-semibold ${STATUS_COLORS[status]}`}>
                                            {cell?.score != null ? `${cell.score}%` : STATUS_LABELS[status]}
                                        </span>
                                    </td>
                                );
                            })}
                        </tr>
                    ))}
                </tbody>
            </table>

            {/* Legend */}
            <div className="flex items-center space-x-4 px-4 py-3 bg-gray-50 border-t border-gray-200 text-xs text-gray-600">
                <span className="font-semibold">Legend:</span>
                {Object.entries(STATUS_COLORS).map(([status, cls]) => (
                    <span key={status} className="flex items-center space-x-1">
                        <span className={`inline-block w-5 h-4 rounded ${cls}`}></span>
                        <span>{STATUS_LABELS[status]}</span>
                    </span>
                ))}
            </div>
        </div>
    );
}
```

---

## 🔧 Step 12 — Frontend: SyllabusCoverageTracker Component

Create `frontend/src/components/SyllabusCoverageTracker.jsx`:

```jsx
export default function SyllabusCoverageTracker({ coverage }) {
    if (!coverage) return null;
    const { total_uploaded, total_tested, untested, coverage_pct } = coverage;

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-4">📚 Syllabus Coverage</h3>

            {/* Progress bar */}
            <div className="mb-4">
                <div className="flex justify-between text-sm mb-1">
                    <span className="text-gray-600">Topics Tested</span>
                    <span className="font-bold text-blue-600">{coverage_pct}%</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-3">
                    <div
                        className="bg-gradient-to-r from-blue-500 to-purple-500 h-3 rounded-full transition-all duration-700"
                        style={{ width: `${coverage_pct}%` }}
                    ></div>
                </div>
                <div className="flex justify-between text-xs text-gray-400 mt-1">
                    <span>{total_tested} tested</span>
                    <span>{total_uploaded} total</span>
                </div>
            </div>

            {/* Untested topics */}
            {untested.length > 0 && (
                <div>
                    <p className="text-xs font-semibold text-orange-600 mb-2">⚠️ Untested Topics:</p>
                    <div className="flex flex-wrap gap-2">
                        {untested.map(t => (
                            <span key={t} className="px-2 py-1 bg-orange-50 border border-orange-200 rounded-md text-xs text-orange-700">
                                {t}
                            </span>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
```

---

## 🔧 Step 13 — Frontend: RemedialWorksheetPanel Component

Create `frontend/src/components/RemedialWorksheetPanel.jsx`:

```jsx
import { useState } from 'react';
import { X, Download, Send } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { generateRemedialWorksheet, shareWorksheet } from '../api/ragApi';

export default function RemedialWorksheetPanel({ alert, students, onClose }) {
    const [worksheet, setWorksheet] = useState('');
    const [loading, setLoading] = useState(false);
    const [sharing, setSharing] = useState(false);
    const [shared, setShared] = useState(false);
    const [error, setError] = useState('');

    const handleGenerate = async () => {
        setLoading(true);
        setError('');
        try {
            const data = await generateRemedialWorksheet(
                alert.topic,
                alert.failing_concepts || []
            );
            setWorksheet(data.worksheet_markdown);
        } catch (e) {
            setError('Failed to generate worksheet. Check your GROQ_API_KEY and try again.');
        } finally {
            setLoading(false);
        }
    };

    const handleDownload = () => {
        const blob = new Blob([worksheet], { type: 'text/markdown' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `remedial_${alert.topic.replace(/\s+/g, '_')}.md`;
        a.click();
        URL.revokeObjectURL(url);
    };

    const handleDeployToStudents = async () => {
        setSharing(true);
        try {
            const studentIds = students.map(s => s.id);
            await shareWorksheet(worksheet, alert.topic, studentIds);
            setShared(true);
        } catch (e) {
            setError('Failed to deploy. Try again.');
        } finally {
            setSharing(false);
        }
    };

    return (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
            <div className="bg-white rounded-2xl shadow-2xl w-full max-w-3xl max-h-[90vh] flex flex-col">
                {/* Header */}
                <div className="flex items-center justify-between px-6 py-4 border-b border-gray-200">
                    <div>
                        <h2 className="font-bold text-gray-900 text-lg">Remedial Worksheet</h2>
                        <p className="text-sm text-gray-500">Topic: <span className="font-semibold text-purple-600">{alert.topic}</span></p>
                    </div>
                    <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-lg">
                        <X size={20} />
                    </button>
                </div>

                {/* Body */}
                <div className="flex-1 overflow-y-auto px-6 py-4">
                    {!worksheet && !loading && (
                        <div className="text-center py-12">
                            <p className="text-gray-500 mb-6">
                                Generate a targeted remedial worksheet for students who failed <strong>{alert.topic}</strong>.
                                <br />
                                <span className="text-xs text-gray-400">Uses uploaded curriculum documents as context.</span>
                            </p>
                            <button
                                onClick={handleGenerate}
                                className="px-8 py-3 bg-gradient-to-r from-purple-600 to-red-500 text-white rounded-xl font-bold
                                           shadow-lg shadow-purple-200 hover:shadow-purple-300 hover:scale-105
                                           transition-all duration-200 animate-pulse hover:animate-none"
                            >
                                ⚡ Generate Remedial Worksheet
                            </button>
                        </div>
                    )}

                    {loading && (
                        <div className="flex flex-col items-center justify-center py-16">
                            <div className="w-12 h-12 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-4"></div>
                            <p className="text-gray-500 text-sm animate-pulse">AI is generating your worksheet...</p>
                        </div>
                    )}

                    {worksheet && (
                        <div className="prose prose-sm max-w-none">
                            <ReactMarkdown>{worksheet}</ReactMarkdown>
                        </div>
                    )}

                    {error && (
                        <p className="text-red-600 text-sm bg-red-50 rounded-lg p-3 mt-4">{error}</p>
                    )}
                </div>

                {/* Footer actions */}
                {worksheet && (
                    <div className="flex items-center justify-end space-x-3 px-6 py-4 border-t border-gray-200 bg-gray-50 rounded-b-2xl">
                        <button
                            onClick={handleDownload}
                            className="flex items-center space-x-2 px-4 py-2 border border-gray-300 rounded-lg text-sm hover:bg-gray-100 transition-colors"
                        >
                            <Download size={16} />
                            <span>Download .md</span>
                        </button>
                        <button
                            onClick={handleDeployToStudents}
                            disabled={sharing || shared}
                            className={`flex items-center space-x-2 px-5 py-2 rounded-lg text-sm font-bold text-white transition-all ${
                                shared
                                    ? 'bg-green-500 cursor-default'
                                    : 'bg-gradient-to-r from-blue-600 to-purple-600 hover:scale-105 shadow-md'
                            }`}
                        >
                            <Send size={16} />
                            <span>{shared ? '✓ Deployed to Students' : sharing ? 'Deploying...' : 'Deploy to All Students'}</span>
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
}
```

> **Note:** This component uses `react-markdown`. Install it: `npm install react-markdown`

---

## 🔧 Step 14 — Frontend: TeacherDashboard Component

Create `frontend/src/components/TeacherDashboard.jsx`:

```jsx
import { useState, useEffect } from 'react';
import { Users, BookOpen, BarChart2, RefreshCw } from 'lucide-react';
import AlertPanel from './AlertPanel';
import ClassroomHeatmap from './ClassroomHeatmap';
import SyllabusCoverageTracker from './SyllabusCoverageTracker';
import RemedialWorksheetPanel from './RemedialWorksheetPanel';
import { getClassHeatmap, getTeacherAlerts, getSyllabusCoverage, getStudents } from '../api/ragApi';

const KNOWN_TOPICS = ["Newton's Laws", "Kinetic Friction", "Thermodynamics", "Waves", "Optics"];

export default function TeacherDashboard({ coaches, documents }) {
    const [heatmapData, setHeatmapData]     = useState(null);
    const [alerts, setAlerts]               = useState([]);
    const [coverage, setCoverage]           = useState(null);
    const [students, setStudents]           = useState([]);
    const [loading, setLoading]             = useState(true);
    const [activeAlert, setActiveAlert]     = useState(null); // for remedial panel
    const [error, setError]                 = useState('');

    const loadData = async () => {
        setLoading(true);
        setError('');
        try {
            const [heatmap, alertsData, coverageData, studentsData] = await Promise.all([
                getClassHeatmap(),
                getTeacherAlerts(),
                getSyllabusCoverage(KNOWN_TOPICS, ["Newton's Laws", "Kinetic Friction"]),
                getStudents(),
            ]);
            setHeatmapData(heatmap);
            setAlerts(alertsData.alerts || []);
            setCoverage(coverageData);
            setStudents(studentsData.students || []);
        } catch (e) {
            setError('Failed to load teacher data. Ensure the backend is running.');
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { loadData(); }, []);

    if (loading) {
        return (
            <div className="flex flex-col items-center justify-center h-64">
                <div className="w-10 h-10 border-4 border-purple-200 border-t-purple-600 rounded-full animate-spin mb-4"></div>
                <p className="text-gray-500 animate-pulse">Loading classroom intelligence...</p>
            </div>
        );
    }

    return (
        <div className="space-y-6 pb-10">
            {/* Page Header */}
            <div className="flex items-center justify-between">
                <div>
                    <h1 className="text-2xl font-bold bg-gradient-to-r from-purple-600 to-red-500 bg-clip-text text-transparent">
                        🏫 Teacher Dashboard
                    </h1>
                    <p className="text-sm text-gray-500 mt-0.5">Classroom Intelligence Engine — EduMorph+</p>
                </div>
                <button
                    onClick={loadData}
                    className="flex items-center space-x-2 px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50 transition-colors"
                >
                    <RefreshCw size={14} />
                    <span>Refresh</span>
                </button>
            </div>

            {error && (
                <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-red-700 text-sm">{error}</div>
            )}

            {/* Stats Row */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                {[
                    { icon: <Users size={20} />, label: 'Students', value: heatmapData?.student_count || 0, color: 'text-blue-600' },
                    { icon: <BookOpen size={20} />, label: 'Topics', value: heatmapData?.topics?.length || 0, color: 'text-purple-600' },
                    { icon: <BarChart2 size={20} />, label: 'Active Alerts', value: alerts.length, color: 'text-red-600' },
                    { icon: <span className="text-lg">📄</span>, label: 'Documents', value: documents.length, color: 'text-green-600' },
                ].map(({ icon, label, value, color }) => (
                    <div key={label} className="bg-white rounded-xl border border-gray-200 p-4 flex items-center space-x-3">
                        <div className={`${color}`}>{icon}</div>
                        <div>
                            <p className="text-2xl font-bold text-gray-800">{value}</p>
                            <p className="text-xs text-gray-500">{label}</p>
                        </div>
                    </div>
                ))}
            </div>

            {/* Alerts */}
            <section>
                <h2 className="font-bold text-gray-700 mb-3">🔔 AI Alerts — Struggling Clusters</h2>
                <AlertPanel
                    alerts={alerts}
                    onGenerateRemedial={(alert) => setActiveAlert(alert)}
                />
            </section>

            {/* Coverage + Heatmap grid */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-1">
                    <SyllabusCoverageTracker coverage={coverage} />
                </div>
                <div className="lg:col-span-2 bg-white rounded-xl border border-gray-200 p-5">
                    <h3 className="font-bold text-gray-800 mb-4">🗺️ Classroom Mastery Heatmap</h3>
                    {heatmapData ? (
                        <ClassroomHeatmap
                            rows={heatmapData.rows}
                            topics={heatmapData.topics}
                            studentCount={heatmapData.student_count}
                        />
                    ) : (
                        <p className="text-gray-400 text-sm">No data available.</p>
                    )}
                </div>
            </div>

            {/* Remedial Panel Modal */}
            {activeAlert && (
                <RemedialWorksheetPanel
                    alert={activeAlert}
                    students={students}
                    onClose={() => setActiveAlert(null)}
                />
            )}
        </div>
    );
}
```

---

## 🔧 Step 15 — Install react-markdown

```powershell
# Run from: b:\Project\Edu\EduMorph-RAG-main\frontend
npm install react-markdown
```

---

## ✅ Step 16 — Verify the Implementation

### 16a — Backend verification

```powershell
# Restart backend (Ctrl+C first, then):
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000

# Test new endpoints:
curl http://localhost:8000/teacher/heatmap
curl http://localhost:8000/teacher/alerts
curl http://localhost:8000/teacher/students
```

Expected: JSON responses with student/heatmap/alert data.

### 16b — Frontend visual verification (manual)

1. Open `http://localhost:3000`
2. **Test the toggle:** Click `🏫 Teacher` in the header → page should switch to TeacherDashboard
3. **Test alerts:** Alerts panel should show "Kinetic Friction" as high-risk
4. **Test heatmap:** Table should show 5 students × 5 topics with Green/Yellow/Red cells
5. **Test remedial generation:** Click ⚡ "Generate Remedial" on any alert → modal opens → click generate → worksheet appears
6. **Test deploy:** Click "Deploy to All Students" → button turns green with ✓
7. **Test download:** Click "Download .md" → file downloads
8. **Return to student mode:** Click `🎓 Student` → original dashboard returns

### 16c — Run existing backend tests

```powershell
# From: b:\Project\Edu\EduMorph-RAG-main (with venv active)
pytest tests/ -v
```

All existing tests should still pass (teacher router doesn't touch existing endpoints).

---

## 📁 Final File Structure After Phase 2

```
backend/
├── data/
│   └── mock_students.json          ← NEW
├── routers/
│   ├── ...existing...
│   └── teacher.py                  ← NEW
├── services/
│   ├── ...existing...
│   └── teacher_service.py          ← NEW
└── main.py                         ← MODIFIED (add teacher router)

frontend/src/
├── context/
│   └── AppContext.jsx              ← NEW
├── api/
│   └── ragApi.js                   ← MODIFIED (add teacher API calls)
├── components/
│   ├── ...existing...
│   ├── TeacherDashboard.jsx        ← NEW
│   ├── AlertPanel.jsx              ← NEW
│   ├── ClassroomHeatmap.jsx        ← NEW
│   ├── SyllabusCoverageTracker.jsx ← NEW
│   └── RemedialWorksheetPanel.jsx  ← NEW
├── App.jsx                         ← MODIFIED (toggle + teacher routing)
└── main.jsx                        ← MODIFIED (AppProvider wrapper)
```

---

## ⚡ Quick Start Summary (Order of Operations)

```
1. cd frontend && npm install @tanstack/react-table react-markdown
2. mkdir backend\data  (from project root)
3. Create backend/data/mock_students.json         (Step 2)
4. Create backend/services/teacher_service.py     (Step 3)
5. Create backend/routers/teacher.py              (Step 4)
6. Edit  backend/main.py                          (Step 5)
7. Create frontend/src/context/AppContext.jsx     (Step 6)
8. Edit  frontend/src/main.jsx                    (Step 7)
9. Edit  frontend/src/App.jsx                     (Step 8)
10. Edit  frontend/src/api/ragApi.js              (Step 9)
11. Create frontend/src/components/AlertPanel.jsx              (Step 10)
12. Create frontend/src/components/ClassroomHeatmap.jsx        (Step 11)
13. Create frontend/src/components/SyllabusCoverageTracker.jsx (Step 12)
14. Create frontend/src/components/RemedialWorksheetPanel.jsx  (Step 13)
15. Create frontend/src/components/TeacherDashboard.jsx        (Step 14)
16. Restart backend → run verification steps                   (Step 16)
```

> ⚠️ **Phase 2 uses mock data** (`mock_students.json`). Real student data persistence is Phase 3 (Supabase).
