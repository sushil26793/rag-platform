import hashlib
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, UploadFile
from qdrant_client.models import FieldCondition, Filter, MatchValue

from app.core.config import settings
from app.services.ingest import run_ingestion
from app.services.parser import ALLOWED

router = APIRouter(prefix="/documents", tags=["documents"])
MAX_BYTES = 20 * 1024 * 1024  # 20 MB


def _docs(request: Request):
    return request.app.state.mongo[settings.mongo_db]["documents"]


@router.post("", status_code=202)
async def upload(request: Request, background: BackgroundTasks, file: UploadFile):
    ext = (file.filename or "").lower().rsplit(".", 1)[-1]
    if ext not in ALLOWED:
        raise HTTPException(400, f"Allowed types: {sorted(ALLOWED)}")

    data = await file.read()
    if not data:
        raise HTTPException(400, "Empty file")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File too large (max 20 MB)")

    sha = hashlib.sha256(data).hexdigest()
    docs = _docs(request)

    existing = await docs.find_one({"sha256": sha})
    if existing:
        if existing["status"] != "failed":
            return {"id": existing["_id"], "status": existing["status"], "duplicate": True}
        await docs.delete_one({"_id": existing["_id"]})  # retry a failed upload

    doc_id = uuid.uuid4().hex
    await docs.insert_one(
        {
            "_id": doc_id,
            "filename": file.filename,
            "sha256": sha,
            "size": len(data),
            "status": "processing",
            "chunks": 0,
            "created_at": datetime.now(timezone.utc),
        }
    )
    background.add_task(run_ingestion, request.app.state, doc_id, file.filename, data)
    return {"id": doc_id, "status": "processing", "duplicate": False}


@router.get("")
async def list_documents(request: Request):
    cursor = _docs(request).find({}, {"sha256": 0}).sort("created_at", -1)
    return [d async for d in cursor]


@router.get("/{doc_id}")
async def get_document(doc_id: str, request: Request):
    doc = await _docs(request).find_one({"_id": doc_id}, {"sha256": 0})
    if not doc:
        raise HTTPException(404, "Not found")
    return doc


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, request: Request):
    await request.app.state.qdrant.delete(
        collection_name=settings.qdrant_collection,
        points_selector=Filter(
            must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]
        ),
    )
    result = await _docs(request).delete_one({"_id": doc_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Not found")
    return {"deleted": doc_id}