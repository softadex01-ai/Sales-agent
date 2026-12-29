"""Local vector store (Qdrant on disk) + local embeddings (fastembed). No paid service."""
import os
import time
import uuid

from . import config

_client = None
_embedder = None
_ready = set()


def _get_client():
    global _client
    if _client is None:
        from qdrant_client import QdrantClient
        os.makedirs(config.DATA_DIR, exist_ok=True)
        _client = QdrantClient(path=os.path.join(config.DATA_DIR, "qdrant"))
    return _client


def embed(texts: list[str]) -> list[list[float]]:
    global _embedder
    if _embedder is None:
        from fastembed import TextEmbedding
        _embedder = TextEmbedding(config.EMBED_MODEL)
    return [v.tolist() for v in _embedder.embed(texts)]


def _require_tenant(payload_or_filter: dict) -> None:
    tid = payload_or_filter.get("tenant_id")
    if not tid or not isinstance(tid, str) or not tid.strip():
        raise ValueError("tenant_id filter is mandatory for vector operations")


def _ensure(col: str):
    if col in _ready:
        return
    from qdrant_client import models
    client = _get_client()
    if not client.collection_exists(col):
        client.create_collection(
            col, vectors_config=models.VectorParams(size=config.EMBED_DIM, distance=models.Distance.COSINE)
        )
    _ready.add(col)


def add(col: str, texts: list[str], payload: dict):
    from qdrant_client import models
    _require_tenant(payload)
    _ensure(col)
    vecs = embed(texts)
    pts = [
        models.PointStruct(id=uuid.uuid4().hex, vector=v, payload={**payload, "text": t, "ts": time.time()})
        for t, v in zip(texts, vecs)
    ]
    _get_client().upsert(col, points=pts)


def search(col: str, query: str, must: dict, k: int = 3) -> list[str]:
    from qdrant_client import models
    _require_tenant(must)
    _ensure(col)
    flt = models.Filter(
        must=[models.FieldCondition(key=key, match=models.MatchValue(value=val)) for key, val in must.items()]
    )
    res = _get_client().query_points(col, query=embed([query])[0], query_filter=flt, limit=k)
    return [p.payload["text"] for p in res.points]
