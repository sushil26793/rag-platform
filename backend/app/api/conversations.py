from fastapi import APIRouter, HTTPException, Request

from app.core.config import settings

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _convs(request: Request):
    return request.app.state.mongo[settings.mongo_db]["conversations"]


@router.get("")
async def list_conversations(request: Request):
    cursor = _convs(request).find({}, {"messages": 0}).sort("updated_at", -1).limit(100)
    return [c async for c in cursor]


@router.get("/{conv_id}")
async def get_conversation(conv_id: str, request: Request):
    conv = await _convs(request).find_one({"_id": conv_id})
    if not conv:
        raise HTTPException(404, "Not found")
    return conv


@router.delete("/{conv_id}")
async def delete_conversation(conv_id: str, request: Request):
    result = await _convs(request).delete_one({"_id": conv_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Not found")
    return {"deleted": conv_id}