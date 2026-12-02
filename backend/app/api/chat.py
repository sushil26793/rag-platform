from typing import Literal

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field
import json
import uuid
from datetime import datetime, timezone
from fastapi.responses import StreamingResponse

from app.core.config import settings
from app.services.rag_graph import (
    NO_ANSWER, build_answer_messages, build_citations, rewrite_question,
)
from app.core.limiter import limiter
from app.services.retrieval import retrieve
router = APIRouter(prefix="/chat", tags=["chat"])


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[Message] = []
    doc_ids: list[str] | None = None


@router.post("")
@limiter.limit("20/minute")
async def chat(body: ChatRequest, request: Request):
    result = await request.app.state.rag.ainvoke(
        {
            "question": body.question,
            "history": [m.model_dump() for m in body.history],
            "doc_ids": body.doc_ids,
        }
    )
    return {
        "answer": result["answer"],
        "citations": result["citations"],
        "standalone_question": result["standalone"],
    }


class StreamRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    doc_ids: list[str] | None = None


def sse(event: str, data: dict) -> str:
    # SSE wire format: "event: name\ndata: {json}\n\n"
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream")
@limiter.limit("20/minute")
async def chat_stream(body: StreamRequest, request: Request):
    state = request.app.state
    convs = state.mongo[settings.mongo_db]["conversations"]
    now = datetime.now(timezone.utc)

    if body.conversation_id:
        conv = await convs.find_one({"_id": body.conversation_id})
        if not conv:
            raise HTTPException(404, "Conversation not found")
    else:
        conv = {
            "_id": uuid.uuid4().hex,
            "title": body.question[:60],
            "messages": [],
            "created_at": now,
            "updated_at": now,
        }
        await convs.insert_one(conv)

    history = [{"role": m["role"], "content": m["content"]} for m in conv["messages"]]

    async def events():
        try:
            yield sse("meta", {"conversation_id": conv["_id"]})

            standalone = await rewrite_question(state, body.question, history)
            contexts = await retrieve(state, standalone, doc_ids=body.doc_ids)
            yield sse("rewrite", {"standalone": standalone})

            if not contexts:
                answer, citations = NO_ANSWER, []
                yield sse("token", {"text": answer})
            else:
                parts = []
                stream = await state.ollama.chat(
                    model=settings.llm_model,
                    messages=build_answer_messages(standalone, contexts),
                    options={"temperature": 0},
                    stream=True,
                )
                async for chunk in stream:
                    piece = chunk.message.content
                    if piece:
                        parts.append(piece)
                        yield sse("token", {"text": piece})
                answer = "".join(parts).strip()
                citations = [] if NO_ANSWER in answer else build_citations(contexts, answer)

            await convs.update_one(
                {"_id": conv["_id"]},
                {
                    "$push": {
                        "messages": {
                            "$each": [
                                {"role": "user", "content": body.question},
                                {"role": "assistant", "content": answer, "citations": citations},
                            ]
                        }
                    },
                    "$set": {"updated_at": datetime.now(timezone.utc)},
                },
            )
            yield sse("done", {"citations": citations})
        except Exception as e:
            yield sse("error", {"message": str(e)})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )