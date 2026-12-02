import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.services.retrieval import retrieve

NO_ANSWER = "I don't have that information in the uploaded documents."

SYSTEM = (
    "You answer questions using ONLY the numbered context. "
    "Cite sources inline like [1] or [2]. "
    f'If the context does not contain the answer, reply exactly: "{NO_ANSWER}"'
)


class RAGState(TypedDict, total=False):
    question: str
    history: list[dict]
    doc_ids: list[str] | None
    standalone: str
    contexts: list[dict]
    answer: str
    citations: list[dict]


# ---------- reusable pieces ----------
async def rewrite_question(app_state, question: str, history: list[dict]) -> str:
    if not history:
        return question
    convo = "\n".join(f"{m['role'].capitalize()}: {m['content']}" for m in history[-4:])
    prompt = f"""Rewrite the follow-up as a standalone question, using the conversation
for context. Do not answer it. Output only the question.

Conversation:
{convo}

Follow-up: {question}
Standalone question:"""
    res = await app_state.ollama.chat(
        model=settings.llm_model,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0},
    )
    return res.message.content.strip()


def build_answer_messages(standalone: str, ctx: list[dict]) -> list[dict]:
    context_text = "\n\n".join(
        f"[{i + 1}] ({c['filename']}, page {c['page']})\n{c['text']}"
        for i, c in enumerate(ctx)
    )
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Context:\n{context_text}\n\nQuestion: {standalone}"},
    ]


def build_citations(ctx: list[dict], answer: str) -> list[dict]:
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    return [
        {
            "n": i + 1,
            "filename": c["filename"],
            "page": c["page"],
            "doc_id": c["doc_id"],
            "chunk_no": c["chunk_no"],
            "score": c["score"],
            "text": c["text"],
        }
        for i, c in enumerate(ctx)
        if (i + 1) in cited
    ]


# ---------- the graph (used by POST /chat) ----------
def build_graph(app_state):
    async def rewrite(s: RAGState):
        return {"standalone": await rewrite_question(app_state, s["question"], s.get("history") or [])}

    async def retrieve_node(s: RAGState):
        return {"contexts": await retrieve(app_state, s["standalone"], doc_ids=s.get("doc_ids"))}

    def route(s: RAGState):
        return "answer" if s.get("contexts") else "no_answer"

    async def no_answer(s: RAGState):
        return {"answer": NO_ANSWER, "citations": []}

    async def answer(s: RAGState):
        ctx = s["contexts"]
        res = await app_state.ollama.chat(
            model=settings.llm_model,
            messages=build_answer_messages(s["standalone"], ctx),
            options={"temperature": 0},
        )
        text = res.message.content.strip()
        if NO_ANSWER in text:
            return {"answer": NO_ANSWER, "citations": []}
        return {"answer": text, "citations": build_citations(ctx, text)}

    g = StateGraph(RAGState)
    g.add_node("rewrite", rewrite)
    g.add_node("retrieve", retrieve_node)
    g.add_node("answer", answer)
    g.add_node("no_answer", no_answer)
    g.add_edge(START, "rewrite")
    g.add_edge("rewrite", "retrieve")
    g.add_conditional_edges("retrieve", route, {"answer": "answer", "no_answer": "no_answer"})
    g.add_edge("answer", END)
    g.add_edge("no_answer", END)
    return g.compile()