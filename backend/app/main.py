from contextlib import asynccontextmanager
import logging
import time 
import uuid

import ollama
from fastapi import FastAPI, Depends, Request
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from pymongo import AsyncMongoClient
from qdrant_client import AsyncQdrantClient
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.documents import router as documents_router
from app.api.conversations import router as conversations_router
from app.api.chat import router as chat_router


from app.api.search import router as search_router
from app.db.qdrant import ensure_collection
from app.services.rag_graph import build_graph
from app.core.limiter import limiter
from app.core.security import require_api_key

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup: create connections once
    app.state.mongo = AsyncMongoClient(settings.mongo_url)
    app.state.qdrant = AsyncQdrantClient(url=settings.qdrant_url)
    app.state.ollama = ollama.AsyncClient(host=settings.ollama_host)

    await ensure_collection(app.state.qdrant, settings.qdrant_collection, settings.embed_dim)
    await app.state.mongo[settings.mongo_db]["documents"].create_index("sha256", unique=True)
    app.state.rag = build_graph(app.state)
    yield
    # shutdown: close them
    await app.state.mongo.close()
    await app.state.qdrant.close()


app = FastAPI(title="Knowledge Assistant", lifespan=lifespan)

logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
log= logging.getLogger("app")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

@app.middleware("http")
async def access_log(request: Request, call_next):
    rid = uuid.uuid4().hex[:8]
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    # log method, path, status, time. NEVER log the question or document text.
    log.info("rid=%s %s %s -> %s %.0fms", rid, request.method, request.url.path, response.status_code, ms)
    response.headers["X-Request-ID"] = rid
    return response
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
protected = [Depends(require_api_key)]
app.include_router(documents_router, dependencies=protected)
app.include_router(search_router, dependencies=protected)
app.include_router(chat_router, dependencies=protected)
app.include_router(conversations_router, dependencies=protected)

# app.include_router(documents_router)
# app.include_router(search_router)
# app.include_router(conversations_router)
# app.include_router(chat_router)

@app.get("/health")
async def health():
    status = {"mongo": False, "qdrant": False, "ollama": False}

    try:
        await app.state.mongo.admin.command("ping")
        status["mongo"] = True
    except Exception:
        pass

    try:
        await app.state.qdrant.get_collections()
        status["qdrant"] = True
    except Exception:
        pass

    try:
        await app.state.ollama.list()
        status["ollama"] = True
    except Exception:
        pass

    return {"ok": all(status.values()), "services": status}