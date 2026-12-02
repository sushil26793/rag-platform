import uuid

from qdrant_client.models import PointStruct

from app.core.config import settings
from app.services.chunker import chunk_pages
from app.services.embeddings import embed_texts
from app.services.parser import parse


async def run_ingestion(state, doc_id: str, filename: str, data: bytes):
    docs = state.mongo[settings.mongo_db]["documents"]
    try:
        pages = parse(filename, data)
        chunks = chunk_pages(pages)
        if not chunks:
            raise ValueError("No extractable text (scanned PDF?)")

        vectors = await embed_texts(state.ollama, [c["text"] for c in chunks])

        points = [
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"{doc_id}:{i}")),
                vector=vectors[i],
                payload={
                    "doc_id": doc_id,
                    "filename": filename,
                    "page": c["page"],
                    "chunk_no": i,
                    "text": c["text"],
                },
            )
            for i, c in enumerate(chunks)
        ]

        for i in range(0, len(points), 100):
            await state.qdrant.upsert(
                collection_name=settings.qdrant_collection, points=points[i : i + 100]
            )

        await docs.update_one({"_id": doc_id}, {"$set": {"status": "ready", "chunks": len(points)}})
    except Exception as e:
        await docs.update_one({"_id": doc_id}, {"$set": {"status": "failed", "error": str(e)}})