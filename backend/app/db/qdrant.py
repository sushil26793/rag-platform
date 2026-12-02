from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PayloadSchemaType, VectorParams


async def ensure_collection(client: AsyncQdrantClient, name: str, dim: int):
    if await client.collection_exists(name):
        return
    await client.create_collection(
        collection_name=name,
        vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
    )
    # index on doc_id so filtering and deleting by document is fast
    await client.create_payload_index(
        collection_name=name,
        field_name="doc_id",
        field_schema=PayloadSchemaType.KEYWORD,
    )