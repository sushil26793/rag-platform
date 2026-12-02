import os

import httpx
from mcp.server.fastmcp import FastMCP
import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import trafilatura
from ddgs import DDGS

# BACKEND = os.getenv("BACKEND_URL", "http://localhost:8000")
BACKEND= "http://localhost:8000"

mcp = FastMCP("knowledge-assistant")


async def _request(method: str, path: str, **kwargs):
    async with httpx.AsyncClient(
        base_url=BACKEND, timeout=120,
        headers={"X-API-Key": os.getenv("API_KEY", "")},
        ) as client:
        res = await client.request(method, path, **kwargs)
        res.raise_for_status()
        return res.json()


@mcp.tool()
async def list_documents() -> str:
    """List the documents in the knowledge base with their id, filename and status."""
    docs = await _request("GET", "/documents")
    if not docs:
        return "The knowledge base is empty."
    return "\n".join(
        f"- {d['filename']} (id: {d['_id']}, status: {d['status']}, chunks: {d['chunks']})"
        for d in docs
    )


@mcp.tool()
async def search_documents(query: str, top_k: int = 4) -> str:
    """Search the knowledge base and return the most relevant passages with
    their source file and page. Use this when you need raw source text."""
    data = await _request("POST", "/search", json={"query": query, "top_k": top_k})
    if not data["results"]:
        return "No relevant passages found."
    return "\n\n".join(
        f"[{i + 1}] {r['filename']}, page {r['page']} (relevance {r['score']:.1f})\n{r['text']}"
        for i, r in enumerate(data["results"])
    )


@mcp.tool()
async def ask_documents(question: str) -> str:
    """Ask a question and get a short answer grounded in the uploaded documents,
    with citations. Says so when the documents don't contain the answer."""
    data = await _request("POST", "/chat", json={"question": question})
    sources = "\n".join(
        f"[{c['n']}] {c['filename']}, page {c['page']}" for c in data["citations"]
    )
    return data["answer"] + (f"\n\nSources:\n{sources}" if sources else "")



NO_ANSWER_MARK = "I don't have that information"


def _web_search_sync(query: str, max_results: int):
    return DDGS().text(query, max_results=max_results)


def _format_web(results: list[dict]) -> str:
    return "\n\n".join(
        f"[W{i + 1}] {r['title']}\n{r['href']}\n{r['body']}"
        for i, r in enumerate(results)
    )


@mcp.tool()
async def web_search(query: str, max_results: int = 5) -> str:
    """Search the public internet. Use ONLY when the knowledge base does not
    contain the answer, or the question is about current/public information."""
    results = await asyncio.to_thread(_web_search_sync, query, max_results)
    if not results:
        return "No web results found."
    return "Source: the public web (not the user's documents).\n\n" + _format_web(results)


def _is_safe_url(url: str) -> bool:
    """Block localhost/private networks so a tool can't be tricked into
    reading internal services (SSRF protection)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    try:
        for info in socket.getaddrinfo(parsed.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
    except socket.gaierror:
        return False
    return True


@mcp.tool()
async def fetch_webpage(url: str) -> str:
    """Fetch a public web page and return its main text (first ~4000 characters).
    Use after web_search when a snippet is not enough."""
    if not _is_safe_url(url):
        return "Blocked: only public http(s) URLs are allowed."
    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        res = await client.get(url, headers={"User-Agent": "knowledge-assistant/1.0"})
        res.raise_for_status()
    text = trafilatura.extract(res.text) or ""
    if not text:
        return "Could not extract readable text from this page."
    return f"Source: {url} (public web)\n\n{text[:4000]}"


@mcp.tool()
async def ask_with_web_fallback(question: str) -> str:
    """Best default tool for questions. First searches the user's own documents.
    If the documents don't contain the answer, falls back to a web search and
    clearly labels which source each part came from."""
    data = await _request("POST", "/chat", json={"question": question})

    if NO_ANSWER_MARK not in data["answer"]:
        sources = "\n".join(
            f"[{c['n']}] {c['filename']}, page {c['page']}" for c in data["citations"]
        )
        return f"Source: the user's documents\n\n{data['answer']}\n\nSources:\n{sources}"

    results = await asyncio.to_thread(_web_search_sync, question, 5)
    if not results:
        return "Not found in the documents, and no web results were found."
    return (
        "Not found in the user's documents. Web results below, "
        "use them to answer and mention that they come from the web.\n\n"
        + _format_web(results)
    )

if __name__ == "__main__":
    mcp.run()  # stdio transport