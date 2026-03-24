"""
EduMorph+ — M₂-Driven Adaptive Quiz
Adjusts question difficulty based on student's Qdrant M₂ memory profile.
"""
from backend.services.db_service import db_cursor
from backend.services.llm_service import get_llm_service
import json, re, logging

logger = logging.getLogger(__name__)

def get_user_mastery(user_id: str):
    try:
        with db_cursor() as (conn, cur):
            cur.execute("SELECT topic, mastery_score FROM concept_mastery WHERE user_id = %s", (user_id,))
            return [{"topic": r[0], "mastery_score": float(r[1])} for r in cur.fetchall()]
    except Exception as e:
        logger.warning(f"Error fetching mastery: {e}")
        return []


def compute_adaptive_difficulty(user_id: str, topic: str) -> str:
    """
    Returns 'easy' | 'medium' | 'hard' based on M₂ mastery score.
    - <40%  mastery → easy (build confidence)
    - 40-74% mastery → medium
    - ≥75%  mastery → hard (stretch goal)
    """
    mastery = get_user_mastery(user_id)
    topic_mastery = next((m for m in mastery if m["topic"].lower() == topic.lower()), None)
    if not topic_mastery:
        return "medium"   # No data: default to medium
    score = topic_mastery["mastery_score"]
    if score < 40:
        return "easy"
    elif score < 75:
        return "medium"
    return "hard"


async def generate_adaptive_quiz(user_id: str, topic: str,
                                  num_questions: int, document_ids: list[str]) -> dict:
    """Generate quiz with difficulty auto-selected from student's M₂ profile."""
    from backend.services.qdrant_service import query_curriculum
    difficulty = compute_adaptive_difficulty(user_id, topic)
    mastery_context = f"Target difficulty: {difficulty.upper()} (auto-selected from student profile)"

    chunks = query_curriculum(topic, n_results=6, document_ids=document_ids)
    context = "\n\n".join(c["text"] for c in chunks)

    prompt = f"""Generate {num_questions} quiz questions about '{topic}'.
{mastery_context}
Context (use ONLY this):
{context}

Return a JSON array:
[{{"id":1,"question":"...","options":["A","B","C","D"],"correct_answer":"A","explanation":"...","difficulty":"{difficulty}"}}]
Output only the JSON array."""

    llm = get_llm_service()
    resp = llm.client.chat.completions.create(
        model=llm.settings.llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3, max_tokens=2048
    )
    raw = resp.choices[0].message.content.strip()
    match = re.search(r"\[[\s\S]*\]", raw)
    questions = json.loads(match.group(0)) if match else []
    return {"questions": questions, "difficulty": difficulty, "topic": topic,
            "auto_difficulty": True, "mastery_context": mastery_context}
