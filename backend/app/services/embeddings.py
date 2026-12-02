import ollama

from app.core.config import settings

# nomic-embed-text was trained with these prefixes; quality drops without them
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


async def embed_texts(client: ollama.AsyncClient, texts: list[str], prefix: str = DOC_PREFIX):
    vectors = []
    for i in range(0, len(texts), 32):  # batches of 32
        batch = [prefix + t for t in texts[i : i + 32]]
        res = await client.embed(model=settings.embed_model, input=batch)
        vectors.extend(res.embeddings)
    return vectors