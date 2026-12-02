from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.services.retrieval import retrieve

router = APIRouter(prefix="/search", tags=["search"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    doc_ids: list[str] | None = None
    top_k: int = Field(default=4, ge=1, le=20)


@router.post("")
async def search(body: SearchRequest, request: Request):
    results = await retrieve(
        request.app.state, body.query, doc_ids=body.doc_ids, keep=body.top_k
    )
    return {"query": body.query, "results": results}