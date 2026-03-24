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
