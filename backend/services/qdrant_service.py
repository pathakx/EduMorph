"""
EduMorph+ — M₂ + M₃ Vector Memory (Qdrant)
M₃: Curriculum Knowledge Base (replaces ChromaDB)
M₂: Per-student error/interaction long-term memory
"""
import logging
from functools import lru_cache
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct, Filter,
    FieldCondition, MatchValue, SearchRequest
)
from backend.config import get_settings

# Attempt to import embedder
try:
    from backend.services.embedder import get_embedding_service as get_embedder
except ImportError:
    # Fallback to importing from document_processor if embedder.py doesn't exist yet
    from backend.services.document_processor import get_embedding_service as get_embedder

logger = logging.getLogger(__name__)
VECTOR_SIZE = 384  # all-MiniLM-L6-v2 output size


@lru_cache(maxsize=1)
def get_qdrant() -> QdrantClient:
    s = get_settings()
    if s.qdrant_api_key:
        return QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key)
    return QdrantClient(url=s.qdrant_url)


def ensure_collections():
    """Create M₂ and M₃ collections if they don't exist."""
    client = get_qdrant()
    s = get_settings()
    for name in [s.qdrant_curriculum_collection, s.qdrant_memory_collection]:
        existing = [c.name for c in client.get_collections().collections]
        if name not in existing:
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            logger.info(f"Created Qdrant collection: {name}")


# ── M₃: Curriculum Knowledge Base ────────────────────────────────────────────

def add_curriculum_chunks(chunks: list[dict]):
    """
    Add document chunks to M₃ (curriculum collection).
    Each chunk: {"id": str, "text": str, "document_id": str, "filename": str}
    """
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    texts = [c["text"] for c in chunks]
    embeddings = embedder.embed_texts(texts)

    points = [
        PointStruct(
            id=abs(hash(c["id"])) % (2**63),
            vector=emb if isinstance(emb, list) else emb.tolist(),
            payload={"text": c["text"], "document_id": c["document_id"],
                     "filename": c["filename"], "chunk_id": c["id"]}
        )
        for c, emb in zip(chunks, embeddings)
    ]
    client.upsert(collection_name=s.qdrant_curriculum_collection, points=points)


def query_curriculum(query_text: str, n_results: int = 5,
                     document_ids: list[str] = None) -> list[dict]:
    """Query M₃ with optional document_id filtering."""
    from backend.services.redis_service import get_cached_embedding, cache_embedding
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    # Check Redis embedding cache (M₁ assists M₃ query)
    cached = get_cached_embedding(query_text)
    if cached:
        query_vector = cached
    else:
        emb = embedder.embed_texts([query_text])[0]
        query_vector = emb if isinstance(emb, list) else emb.tolist()
        cache_embedding(query_text, query_vector)

    query_filter = None
    if document_ids:
        query_filter = Filter(must=[
            FieldCondition(key="document_id", match=MatchValue(any=document_ids))
        ])

    try:
        results = client.search(
            collection_name=s.qdrant_curriculum_collection,
            query_vector=query_vector,
            query_filter=query_filter,
            limit=n_results,
            with_payload=True
        )
        return [{"text": r.payload["text"], "filename": r.payload.get("filename",""),
                 "score": r.score, "chunk_id": r.payload.get("chunk_id","")} for r in results]
    except Exception as e:
        logger.warning(f"Qdrant query failed (WinError 10061 usually implies Docker container isn't running): {e}")
        return []


# ── M₂: Student Long-Term Memory ──────────────────────────────────────────────

def store_student_error(user_id: str, concept: str, question: str, wrong_answer: str):
    """Embed and store a student's wrong answer in M₂ for future personalization."""
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    text = f"Error: {concept}\nQuestion: {question}\nWrong answer: {wrong_answer}"
    emb = embedder.embed_texts([text])[0]
    embedding = emb if isinstance(emb, list) else emb.tolist()

    import uuid, datetime
    client.upsert(
        collection_name=s.qdrant_memory_collection,
        points=[PointStruct(
            id=abs(hash(f"{user_id}:{concept}:{question}")) % (2**63),
            vector=embedding,
            payload={"user_id": user_id, "concept": concept, "question": question,
                     "wrong_answer": wrong_answer,
                     "recorded_at": datetime.datetime.utcnow().isoformat()}
        )]
    )


def get_student_weak_areas(user_id: str, query_text: str, n: int = 3) -> list[dict]:
    """Retrieve M₂ memories relevant to a query — used by Socratic tutor."""
    embedder = get_embedder()
    ensure_collections()
    client = get_qdrant()
    s = get_settings()

    emb = embedder.embed_texts([query_text])[0]
    query_vector = emb if isinstance(emb, list) else emb.tolist()
    results = client.search(
        collection_name=s.qdrant_memory_collection,
        query_vector=query_vector,
        query_filter=Filter(must=[
            FieldCondition(key="user_id", match=MatchValue(value=user_id))
        ]),
        limit=n, with_payload=True
    )
    return [{"concept": r.payload["concept"], "wrong_answer": r.payload["wrong_answer"],
             "score": r.score} for r in results]
