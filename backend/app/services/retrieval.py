import asyncio

from qdrant_client.models import FieldCondition, Filter, MatchAny
from sentence_transformers import CrossEncoder

from app.core.config import settings
from app.services.embeddings import QUERY_PREFIX, embed_texts

_reranker = None


def get_reranker() -> CrossEncoder:
    global _reranker
    if _reranker is None:
        _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    return _reranker


async def retrieve(
    state,
    question: str,
    doc_ids: list[str] | None = None,
    fetch: int = 10,
    keep: int = 4,
    min_score: float = -2.0,
):
    # 1. embed the question (with the query prefix)
    qvec = (await embed_texts(state.ollama, [question], prefix=QUERY_PREFIX))[0]

    # 2. optional filter: only search inside chosen documents
    flt = None
    if doc_ids:
        flt = Filter(must=[FieldCondition(key="doc_id", match=MatchAny(any=doc_ids))])

    # 3. wide, fast vector search
    res = await state.qdrant.query_points(
        collection_name=settings.qdrant_collection,
        query=qvec,
        query_filter=flt,
        limit=fetch,
    )
    hits = res.points
    if not hits:
        return []

    # 4. rerank (CPU-heavy, so run it off the event loop)
    pairs = [(question, h.payload["text"]) for h in hits]
    scores = await asyncio.to_thread(get_reranker().predict, pairs)
    ranked = sorted(zip(scores, hits), key=lambda x: x[0], reverse=True)
    return [
        {
            "score": float(s),
            "vector_score": h.score,
            "text": h.payload["text"],
            "filename": h.payload["filename"],
            "page": h.payload["page"],
            "doc_id": h.payload["doc_id"],
            "chunk_no": h.payload["chunk_no"],
        }
        for s, h in ranked[:keep]
        if s >= min_score
    ]