"""Phase 2 structured conversation agent pipeline."""
import re

from sqlalchemy import select

from . import agent, db
from .models import Packet, Product

INTENT_TO_CATEGORIES: dict[str, list[str]] = {
    "how_to_use": ["usage_and_features", "installation"],
    "installation": ["installation", "usage_and_features"],
    "troubleshooting": ["troubleshooting", "safety"],
    "warranty_claim": ["warranty", "service_and_repair"],
    "service_request": ["service_and_repair", "contact_and_service_centres"],
    "return": ["returns", "warranty"],
    "complaint": ["service_and_repair", "returns", "warranty"],
    "other": ["other", "usage_and_features"],
}

_URDU_SCRIPT_RE = re.compile(r"[\u0600-\u06FF]")
_ROMAN_URDU_WORDS = {
    "mera", "meri", "mere", "hai", "hain", "nahi", "nhi", "kya", "kaise", "kitni", "kitna",
    "chalta", "chal", "karna", "karein", "karo", "krna", "kharaab", "kharab", "thanda",
    "masla", "shikayat", "wapas", "rabta", "bhej", "bhejo", "chahiye", "aap", "mujhe", "ka", "ki",
}

_INTENT_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("warranty_claim", ("warranty", "guarantee", "varanti", "وارنٹی", "claim")),
    ("return", ("return", "refund", "wapas", "waapas", "exchange", "واپس", "ریفنڈ")),
    ("installation", ("install", "installation", "lagana", "lagayein", "setup", "mount", "تنصیب", "لگانا")),
    ("troubleshooting", ("not cooling", "not working", "error", "broken", "leak", "noise", "thanda nahi", "kharab", "masla", "band", "خراب", "مسئلہ", "ٹھنڈا نہیں")),
    ("service_request", ("technician", "repair", "service center", "service centre", "mistri", "call", "mechanic", "مرمت", "ٹیکنیشن")),
    ("complaint", ("angry", "cheat", "fraud", "consumer court", "legal", "worst", "shikayat", "شکایت", "عدالت")),
    ("how_to_use", ("how to", "use", "mode", "setting", "temperature", "button", "manual", "kaise", "استعمال", "کیسے")),
]


def detect_language(text: str) -> str:
    if _URDU_SCRIPT_RE.search(text or ""):
        return "ur"
    tokens = set(re.findall(r"[a-z]+", (text or "").lower()))
    if len(tokens & _ROMAN_URDU_WORDS) >= 2:
        return "roman_ur"
    return "en"


def classify_intent(text: str) -> dict:
    """Classify customer message intent and language using fast keyword rules."""
    low = (text or "").lower()
    lang = detect_language(text)
    for intent, kws in _INTENT_KEYWORDS:
        if any(kw in low for kw in kws):
            return {"intent": intent, "language": lang, "product_hint": ""}
    return {"intent": "other", "language": lang, "product_hint": ""}


def choose_product(company_id: str, product_hint: str = "") -> Product | None:
    """Choose product if company has one product or hint matches name/model."""
    with db.get_session() as s:
        products = s.execute(select(Product).where(Product.company_id == company_id)).scalars().all()
        if not products:
            return None
        if len(products) == 1:
            p = products[0]
            s.expunge(p)
            return p
        hint = (product_hint or "").lower()
        if hint:
            for p in products:
                if hint in p.name.lower() or (p.model and hint in p.model.lower()):
                    s.expunge(p)
                    return p
        return None


_STOP_WORDS = {
    "the", "is", "are", "was", "were", "a", "an", "to", "for", "of", "in", "on", "at",
    "and", "or", "my", "me", "i", "you", "your", "do", "does", "can", "how", "what", "when",
    "where", "should", "with", "has", "have", "it", "this", "that", "be",
}


def _score_packet(query: str, pkt: Packet) -> float:
    q_words = {w for w in re.findall(r"\w+", (query or "").lower()) if w not in _STOP_WORDS and len(w) > 1}
    if not q_words:
        q_words = set(re.findall(r"\w+", (query or "").lower()))
    if not q_words:
        return 0.0
    p_text = f"{pkt.title} {pkt.symptom} {pkt.text}".lower()
    p_words = set(re.findall(r"\w+", p_text))
    overlap = len(q_words & p_words)
    return overlap / max(1, len(q_words))


def retrieve_packets(
    company_id: str,
    product_id: str | None,
    categories: list[str],
    query: str,
    k: int = 4,
    min_score: float = 0.15,
) -> list[dict]:
    """Company- and product-scoped packet retrieval with fallback across all categories."""
    if not company_id:
        raise ValueError("company_id is required")
    with db.get_session() as s:
        stmt = select(Packet).where(Packet.company_id == company_id)
        if product_id:
            stmt = stmt.where(Packet.product_id == product_id)
        all_packets = s.execute(stmt).scalars().all()

    def rank(cands: list[Packet]) -> list[tuple[float, Packet]]:
        scored = [(_score_packet(query, p), p) for p in cands]
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored

    filtered = [p for p in all_packets if p.category in categories] if categories else all_packets
    ranked = rank(filtered)
    if not ranked or ranked[0][0] < min_score:
        ranked = rank(all_packets)

    results = []
    for score, p in ranked[:k]:
        if score >= min_score:
            results.append(
                {
                    "id": p.id,
                    "title": p.title,
                    "category": p.category,
                    "text": p.text,
                    "score": round(score, 3),
                }
            )
    return results


def estimate_tokens(text: str) -> int:
    return max(1, len(text or "") // 4)


def trim_packets_to_budget(base_prompt: str, packets: list[dict], max_tokens: int = 2500) -> list[dict]:
    """Drop lowest-ranked packets until prompt stays under max_tokens."""
    kept = list(packets)
    while kept:
        kb_blob = "\n---\n".join(p["text"] for p in kept)
        if estimate_tokens(base_prompt) + estimate_tokens(kb_blob) <= max_tokens:
            break
        kept.pop()
    return kept


def not_found_reply(language: str) -> str:
    if language == "ur":
        return "معذرت، یہ معلومات دستیاب مینوئل میں موجود نہیں ہے۔ میں آپ کو ہمارے نمائندے سے جوڑ رہا ہوں۔"
    if language == "roman_ur":
        return "Maazrat, yeh maloomat manual mein mojood nahi hai. Main aap ko hamare representative se connect kar raha hoon."
    return "Sorry, this information is not covered in the manual. I am connecting you with a human agent."
