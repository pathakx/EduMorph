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
