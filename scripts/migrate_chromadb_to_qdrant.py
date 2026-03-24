"""One-time migration: ChromaDB M₃ → Qdrant M₃"""
import sys, os
sys.path.insert(0, os.path.abspath("."))

from backend.services.vector_store import get_vector_store
from backend.services.qdrant_service import add_curriculum_chunks, ensure_collections

def migrate():
    ensure_collections()
    vs = get_vector_store()
    # Get all documents from ChromaDB
    result = vs._collection.get(include=["documents", "metadatas"])
    docs = result.get("documents", [])
    metas = result.get("metadatas", [])
    ids = result.get("ids", [])

    chunks = [
        {
            "id": ids[i],
            "text": docs[i],
            "document_id": metas[i].get("document_id", ""),
            "filename": metas[i].get("filename", "unknown")
        }
        for i in range(len(docs))
    ]
    print(f"Migrating {len(chunks)} chunks from ChromaDB → Qdrant...")
    if chunks:
        add_curriculum_chunks(chunks)
    print("Migration complete ✅")

if __name__ == "__main__":
    migrate()
