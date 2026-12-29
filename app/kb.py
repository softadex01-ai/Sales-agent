"""Per-tenant knowledge base (manuals, warranty policy, FAQs)."""
from . import vectors

COL = "kb"


def chunk(text: str, size: int = 800, overlap: int = 100) -> list[str]:
    text = " ".join(text.split())
    out, i = [], 0
    while i < len(text):
        out.append(text[i : i + size])
        i += size - overlap
    return [c for c in out if c.strip()]


def add_text(tenant_id: str, text: str, source: str = "manual") -> int:
    if not tenant_id or not tenant_id.strip():
        raise ValueError("tenant_id is required")
    chunks = chunk(text)
    if chunks:
        vectors.add(COL, chunks, {"tenant_id": tenant_id, "source": source})
    return len(chunks)


def search(tenant_id: str, query: str, k: int = 3) -> list[str]:
    if not tenant_id or not tenant_id.strip():
        raise ValueError("tenant_id is required")
    return vectors.search(COL, query, {"tenant_id": tenant_id}, k)
