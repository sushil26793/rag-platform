import uuid
from datetime import datetime, timezone

from app.core.config import settings


def col(state):
    return state.mongo[settings.mongo_db]["conversations"]


def _now():
    return datetime.now(timezone.utc)


async def create(state, title: str) -> str:
    cid = uuid.uuid4().hex
    await col(state).insert_one(
        {"_id": cid, "title": title, "messages": [], "created_at": _now(), "updated_at": _now()}
    )
    return cid


async def get(state, cid: str):
    return await col(state).find_one({"_id": cid})


async def add_message(state, cid: str, role: str, content: str, citations=None):
    msg = {"role": role, "content": content, "created_at": _now()}
    if citations is not None:
        msg["citations"] = citations
    await col(state).update_one(
        {"_id": cid}, {"$push": {"messages": msg}, "$set": {"updated_at": _now()}}
    )