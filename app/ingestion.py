"""Manual ingestion: page extraction, windowing, packet validation, deduplication, and resume."""
import difflib
import hashlib
import json
import logging
import os
import re
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pypdf import PdfReader
from sqlalchemy import func, select

from . import db, uploads
from .models import Manual, Packet, Product

log = logging.getLogger("ingestion")

ALLOWED_CATEGORIES = (
    "warranty",
    "returns",
    "service_and_repair",
    "troubleshooting",
    "installation",
    "usage_and_features",
    "safety",
    "specifications",
    "contact_and_service_centres",
    "other",
)

PacketCategory = Literal[
    "warranty",
    "returns",
    "service_and_repair",
    "troubleshooting",
    "installation",
    "usage_and_features",
    "safety",
    "specifications",
    "contact_and_service_centres",
    "other",
]


class PacketDraft(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(..., min_length=1, max_length=100)
    category: PacketCategory
    symptom: str = Field(default="", max_length=128)
    text: str = Field(..., min_length=1, max_length=1200)
    page_from: int = Field(default=1, ge=1)
    page_to: int = Field(default=1, ge=1)


def compute_text_hash(text: str) -> str:
    norm = " ".join((text or "").lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def extract_pages(stored_path: str, ocr_fn: Callable[[bytes, int], str] | None = None) -> list[str]:
    """Extract text page by page from PDF, DOCX, or TXT."""
    _, ext = os.path.splitext(stored_path.lower())
    if ext == ".pdf":
        reader = PdfReader(stored_path)
        pages = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = uploads.strip_control_chars(page.extract_text() or "").strip()
            if len(txt) < 30 and ocr_fn is not None:
                try:
                    txt = uploads.strip_control_chars(ocr_fn(b"", idx) or "").strip()
                except Exception:
                    log.warning("ocr fallback failed on page=%s", idx)
            pages.append(txt)
        return pages
    if ext == ".docx":
        import docx
        document = docx.Document(stored_path)
        full = uploads.strip_control_chars("\n".join(p.text for p in document.paragraphs))
        return _split_into_pages(full)
    with open(stored_path, encoding="utf-8", errors="ignore") as f:
        full = uploads.strip_control_chars(f.read())
    return _split_into_pages(full)


def _split_into_pages(text: str, page_chars: int = 2500) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    return [cleaned[i : i + page_chars] for i in range(0, len(cleaned), page_chars)]


def build_windows(pages: list[str], window_size: int = 4, overlap: int = 1, max_chars: int = 6000) -> list[dict]:
    """Group pages into overlapping windows capped at max_chars."""
    if not pages:
        return []
    windows = []
    i = 0
    step = max(1, window_size - overlap)
    while i < len(pages):
        end = min(len(pages), i + window_size)
        chunk_text = "\n\n".join(f"[Page {p_idx + 1}]\n{pages[p_idx]}" for p_idx in range(i, end))
        while len(chunk_text) > max_chars and end > i + 1:
            end -= 1
            chunk_text = "\n\n".join(f"[Page {p_idx + 1}]\n{pages[p_idx]}" for p_idx in range(i, end))
        if len(chunk_text) > max_chars:
            chunk_text = chunk_text[:max_chars]
        windows.append({"page_from": i + 1, "page_to": end, "text": chunk_text})
        if end >= len(pages):
            break
        i += step
    return windows


def _guess_category(heading: str, body: str) -> str:
    probe = f"{heading} {body}".lower()
    if any(w in probe for w in ("warranty", "guarantee", "compressor")):
        return "warranty"
    if any(w in probe for w in ("return", "refund", "exchange")):
        return "returns"
    if any(w in probe for w in ("troubleshoot", "not cooling", "error code", "fault", "problem", "issue")):
        return "troubleshooting"
    if any(w in probe for w in ("install", "mounting", "setup", "placement", "unbox")):
        return "installation"
    if any(w in probe for w in ("safety", "warning", "caution", "hazard", "shock")):
        return "safety"
    if any(w in probe for w in ("spec", "voltage", "dimension", "weight", "capacity", "watt")):
        return "specifications"
    if any(w in probe for w in ("service centre", "service center", "helpline", "contact", "call us", "hotline")):
        return "contact_and_service_centres"
    if any(w in probe for w in ("service", "repair", "technician", "maintenance")):
        return "service_and_repair"
    if any(w in probe for w in ("usage", "feature", "mode", "temperature", "button", "how to")):
        return "usage_and_features"
    return "other"


def heuristic_extract_packets(window_text: str, page_from: int, page_to: int) -> list[dict]:
    """Deterministic section splitter used when no live LLM key is configured or in tests."""
    sections = re.split(r"\n(?=#+\s+|[A-Z][A-Za-z0-9 &/\-]{2,40}:\s*\n)", window_text.strip())
    out = []
    for sec in sections:
        cleaned = re.sub(r"^\[Page \d+\]\s*", "", sec.strip())
        if len(cleaned) < 20:
            continue
        lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
        if not lines:
            continue
        title = re.sub(r"^#+\s*", "", lines[0]).rstrip(":")[:100]
        body = " ".join(lines[1:]) if len(lines) > 1 else lines[0]
        body = body.strip()[:1200]
        if not body:
            continue
        cat = _guess_category(title, body)
        symptom = ""
        if cat == "troubleshooting":
            symptom = title.lower()[:100]
        out.append(
            {
                "title": title or "Section",
                "category": cat,
                "symptom": symptom,
                "text": body,
                "page_from": page_from,
                "page_to": page_to,
            }
        )
    return out


def merge_near_duplicates(packets: list[PacketDraft], threshold: float = 0.9) -> list[PacketDraft]:
    """Merge packets with identical category/title and text similarity above threshold."""
    kept: list[PacketDraft] = []
    for pkt in packets:
        dup = False
        for existing in kept:
            if existing.category == pkt.category and existing.title.lower() == pkt.title.lower():
                sim = difflib.SequenceMatcher(None, existing.text.lower(), pkt.text.lower()).ratio()
                if sim > threshold:
                    dup = True
                    break
        if not dup:
            kept.append(pkt)
    return kept


def process_manual(
    manual_id: str,
    extract_fn: Callable[[str, str, int, int], list[dict]] | None = None,
    stop_after_windows: int | None = None,
    embed_upsert_fn: Callable[[list[dict]], None] | None = None,
) -> str:
    """Process a manual into topic packets, resumable from windows_done."""
    with db.get_session() as s:
        manual = s.get(Manual, manual_id)
        if not manual:
            return "failed"
        product = s.get(Product, manual.product_id)
        product_name = product.name if product else "Product"
        stored_path = manual.stored_path
        company_id = manual.company_id
        product_id = manual.product_id
        start_window = int(manual.windows_done or 0)
        manual.status = "processing"
        manual.error = ""
        s.commit()

    try:
        pages = extract_pages(stored_path)
    except Exception as e:
        with db.get_session() as s:
            m = s.get(Manual, manual_id)
            if m:
                m.status = "failed"
                m.error = f"Extraction failed: {type(e).__name__}"
                s.commit()
        return "failed"

    windows = build_windows(pages)
    with db.get_session() as s:
        m = s.get(Manual, manual_id)
        if m:
            m.pages = len(pages)
            m.windows_total = len(windows)
            s.commit()

    fn = extract_fn or (lambda pname, wtxt, pf, pt: heuristic_extract_packets(wtxt, pf, pt))
    failed_windows = 0
    errors: list[str] = []
    processed_this_run = 0
    to_upsert: list[dict] = []

    for idx in range(start_window, len(windows)):
        if stop_after_windows is not None and processed_this_run >= stop_after_windows:
            return "processing"
        win = windows[idx]
        valid_drafts: list[PacketDraft] = []
        ok = False
        for attempt in range(3):
            try:
                raw_list = fn(product_name, win["text"], win["page_from"], win["page_to"])
                if not isinstance(raw_list, list):
                    raise ValueError("Extractor did not return a list")
                for item in raw_list:
                    valid_drafts.append(PacketDraft.model_validate(item))
                ok = True
                break
            except (ValidationError, ValueError, json.JSONDecodeError) as e:
                if attempt == 2:
                    errors.append(f"window {idx}: {type(e).__name__}")
        if not ok:
            failed_windows += 1

        valid_drafts = merge_near_duplicates(valid_drafts)
        with db.get_session() as s:
            for d in valid_drafts:
                th = compute_text_hash(d.text)
                exists = s.execute(
                    select(Packet.id).where(Packet.manual_id == manual_id, Packet.text_hash == th)
                ).scalar_one_or_none()
                if exists:
                    continue
                pkt = Packet(
                    company_id=company_id,
                    product_id=product_id,
                    manual_id=manual_id,
                    category=d.category,
                    symptom=d.symptom if d.category == "troubleshooting" else "",
                    title=d.title[:100],
                    text=d.text[:1200],
                    text_hash=th,
                    page_from=max(1, min(d.page_from, len(pages) or 1)),
                    page_to=max(1, min(max(d.page_from, d.page_to), len(pages) or 1)),
                    edited_by_human=False,
                )
                s.add(pkt)
                s.flush()
                to_upsert.append(
                    {
                        "id": pkt.id,
                        "company_id": company_id,
                        "product_id": product_id,
                        "category": pkt.category,
                        "title": pkt.title,
                        "text": pkt.text,
                    }
                )
            m = s.get(Manual, manual_id)
            if m:
                m.windows_done = idx + 1
                m.packets_count = int(
                    s.execute(select(func.count(Packet.id)).where(Packet.manual_id == manual_id)).scalar() or 0
                )
            s.commit()
        processed_this_run += 1

    if embed_upsert_fn and to_upsert:
        try:
            embed_upsert_fn(to_upsert)
        except Exception:
            log.warning("vector upsert failed for manual=%s", manual_id)

    total = max(1, len(windows))
    fail_ratio = failed_windows / total
    final_status = "done" if fail_ratio < 0.2 else "failed"
    with db.get_session() as s:
        m = s.get(Manual, manual_id)
        if m:
            m.status = final_status
            if errors:
                m.error = "; ".join(errors)[:500]
            m.packets_count = int(
                s.execute(select(func.count(Packet.id)).where(Packet.manual_id == manual_id)).scalar() or 0
            )
            s.commit()
    return final_status
