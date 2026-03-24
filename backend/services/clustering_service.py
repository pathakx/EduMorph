"""
EduMorph+ — Student Clustering Algorithm (Classroom Intelligence Engine)
Groups students by quiz performance to identify failing clusters.
"""
import logging
from backend.services.db_service import db_cursor

logger = logging.getLogger(__name__)


def cluster_students_by_topic(topic: str) -> dict:
    """
    Partition students into 3 clusters for a given topic:
    - mastered (≥75%), developing (40-74%), struggling (<40%)
    """
    rows = []
    try:
        with db_cursor() as (conn, cur):
            cur.execute("SELECT user_id, score FROM quiz_attempts WHERE topic = %s", (topic,))
            rows = [{"user_id": r[0], "score": float(r[1])} for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to fetch clustering data: {e}")

    if not rows:
        return {"topic": topic, "clusters": {}, "total_students": 0}

    # Aggregate per-student average
    student_scores: dict = {}
    for row in rows:
        uid = row["user_id"]
        student_scores.setdefault(uid, []).append(row["score"])

    clusters = {"mastered": [], "developing": [], "struggling": []}
    for uid, scores in student_scores.items():
        avg = sum(scores) / len(scores)
        if avg >= 75:
            clusters["mastered"].append(uid)
        elif avg >= 40:
            clusters["developing"].append(uid)
        else:
            clusters["struggling"].append(uid)

    return {
        "topic": topic,
        "clusters": clusters,
        "total_students": len(student_scores),
        "struggling_count": len(clusters["struggling"]),
        "struggling_pct": round(len(clusters["struggling"]) / len(student_scores) * 100)
    }


def cluster_all_topics() -> list[dict]:
    """Run clustering across all topics with quiz data."""
    unique_topics = []
    try:
        with db_cursor() as (conn, cur):
            cur.execute("SELECT DISTINCT topic FROM quiz_attempts")
            unique_topics = [r[0] for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to fetch clustering topics: {e}")
    return [cluster_students_by_topic(t) for t in unique_topics]


async def generate_lesson_plan(topic: str, cluster_info: dict) -> str:
    """Generate a targeted lesson plan for the struggling cluster."""
    from backend.services.llm_service import get_llm_service
    from backend.services.qdrant_service import query_curriculum

    struggling_pct = cluster_info.get("struggling_pct", 0)
    struggling_count = cluster_info.get("struggling_count", 0)
    chunks = query_curriculum(topic, n_results=5)
    context = "\n\n".join(c["text"] for c in chunks)

    prompt = f"""You are an expert educator. {struggling_count} students ({struggling_pct}%) are struggling with '{topic}'.

Curriculum reference:
{context}

Write a structured 45-minute lesson plan in Markdown for a teacher to deliver to these students.
Include: Learning objectives, Warm-up (5 min), Direct instruction (15 min), Guided practice (15 min), Independent activity (10 min), Exit ticket."""

    llm = get_llm_service()
    resp = llm.client.chat.completions.create(
        model=llm.settings.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4, max_tokens=2048
    )
    return resp.choices[0].message.content.strip()
