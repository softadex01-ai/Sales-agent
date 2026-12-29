"""Phase 2 routes: Products CRUD, manual upload/status, and packet review API."""
import hashlib
import os
import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select

from . import auth, config, db, ingestion, schemas, uploads
from .models import Manual, Packet, Product, User

router = APIRouter(tags=["manuals"])
_admin = Depends(auth.require_role("company_admin"))
_staff = Depends(auth.require_role("company_admin", "team_member"))


class ProductIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, max_length=200)
    model: str = Field(default="", max_length=128)
    category: str = Field(default="", max_length=100)
    warranty_months: int = Field(default=12, ge=0, le=240)


class ProductUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=200)
    model: str | None = Field(default=None, max_length=128)
    category: str | None = Field(default=None, max_length=100)
    warranty_months: int | None = Field(default=None, ge=0, le=240)


class PacketUpdateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=100)
    category: Literal[
        "warranty", "returns", "service_and_repair", "troubleshooting",
        "installation", "usage_and_features", "safety", "specifications",
        "contact_and_service_centres", "other",
    ] | None = None
    text: str | None = Field(default=None, min_length=1, max_length=1200)


# ---------- Products ----------
@router.post("/products")
def create_product(body: ProductIn, user: User = _admin):
    with db.get_session() as s:
        p = Product(
            company_id=user.company_id,
            name=body.name,
            model=body.model,
            category=body.category,
            warranty_months=body.warranty_months,
        )
        s.add(p)
        s.commit()
        s.refresh(p)
        return {"id": p.id, "name": p.name, "model": p.model, "category": p.category, "warranty_months": p.warranty_months}


@router.get("/products")
def list_products(user: User = _staff):
    with db.get_session() as s:
        rows = s.execute(select(Product).where(Product.company_id == user.company_id).order_by(Product.created_at)).scalars().all()
    return [{"id": r.id, "name": r.name, "model": r.model, "category": r.category, "warranty_months": r.warranty_months} for r in rows]


@router.get("/products/{product_id}")
def get_product(product_id: str, user: User = _staff):
    schemas.validate_id(product_id, "product_id")
    with db.get_session() as s:
        p = s.execute(select(Product).where(Product.id == product_id, Product.company_id == user.company_id)).scalar_one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        return {"id": p.id, "name": p.name, "model": p.model, "category": p.category, "warranty_months": p.warranty_months}


@router.patch("/products/{product_id}")
def update_product(product_id: str, body: ProductUpdateIn, user: User = _admin):
    schemas.validate_id(product_id, "product_id")
    with db.get_session() as s:
        p = s.execute(select(Product).where(Product.id == product_id, Product.company_id == user.company_id)).scalar_one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        for field in ("name", "model", "category", "warranty_months"):
            val = getattr(body, field)
            if val is not None:
                setattr(p, field, val)
        s.commit()
        return {"id": p.id, "name": p.name, "model": p.model, "category": p.category, "warranty_months": p.warranty_months}


@router.delete("/products/{product_id}")
def delete_product(product_id: str, user: User = _admin):
    schemas.validate_id(product_id, "product_id")
    with db.get_session() as s:
        p = s.execute(select(Product).where(Product.id == product_id, Product.company_id == user.company_id)).scalar_one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")
        s.delete(p)
        s.commit()
    return {"ok": True}


# ---------- Manuals ----------
@router.post("/products/{product_id}/manuals")
def upload_manual(
    product_id: str,
    bg: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = _admin,
):
    schemas.validate_id(product_id, "product_id")
    with db.get_session() as s:
        p = s.execute(select(Product).where(Product.id == product_id, Product.company_id == user.company_id)).scalar_one_or_none()
        if not p:
            raise HTTPException(status_code=404, detail="Product not found")

    filename = file.filename or "manual.txt"
    _, ext = os.path.splitext(filename.lower())
    if ext not in uploads.ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Unsupported file type")
    raw = file.file.read(config.MAX_UPLOAD_BYTES + 1)
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds size limit")
    uploads._check_signature(ext, raw)

    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    stored_path = os.path.join(config.UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}")
    with open(stored_path, "wb") as f:
        f.write(raw)

    content_hash = hashlib.sha256(raw).hexdigest()
    with db.get_session() as s:
        manual = Manual(
            company_id=user.company_id,
            product_id=product_id,
            filename_original=os.path.basename(filename)[:255],
            stored_path=stored_path,
            content_hash=content_hash,
            status="queued",
        )
        s.add(manual)
        s.commit()
        manual_id = manual.id

    bg.add_task(ingestion.process_manual, manual_id)
    return {"id": manual_id, "status": "queued"}


@router.get("/manuals/{manual_id}")
def get_manual(manual_id: str, user: User = _staff):
    schemas.validate_id(manual_id, "manual_id")
    with db.get_session() as s:
        m = s.execute(select(Manual).where(Manual.id == manual_id, Manual.company_id == user.company_id)).scalar_one_or_none()
        if not m:
            raise HTTPException(status_code=404, detail="Manual not found")
        cat_rows = s.execute(
            select(Packet.category, func.count(Packet.id))
            .where(Packet.manual_id == manual_id, Packet.company_id == user.company_id)
            .group_by(Packet.category)
        ).all()
        counts = {r[0]: int(r[1]) for r in cat_rows}
        return {
            "id": m.id,
            "product_id": m.product_id,
            "filename_original": m.filename_original,
            "status": m.status,
            "pages": m.pages,
            "windows_total": m.windows_total,
            "windows_done": m.windows_done,
            "packets_count": m.packets_count,
            "counts_by_category": counts,
            "error": m.error,
        }


@router.get("/manuals/{manual_id}/packets")
def list_manual_packets(manual_id: str, category: str | None = Query(None), user: User = _staff):
    schemas.validate_id(manual_id, "manual_id")
    with db.get_session() as s:
        m = s.execute(select(Manual).where(Manual.id == manual_id, Manual.company_id == user.company_id)).scalar_one_or_none()
        if not m:
            raise HTTPException(status_code=404, detail="Manual not found")
        stmt = select(Packet).where(Packet.manual_id == manual_id, Packet.company_id == user.company_id)
        if category:
            stmt = stmt.where(Packet.category == category)
        rows = s.execute(stmt.order_by(Packet.page_from, Packet.title)).scalars().all()
    return [
        {
            "id": r.id,
            "category": r.category,
            "symptom": r.symptom,
            "title": r.title,
            "text": r.text,
            "page_from": r.page_from,
            "page_to": r.page_to,
            "edited_by_human": r.edited_by_human,
        }
        for r in rows
    ]


@router.patch("/packets/{packet_id}")
def update_packet(packet_id: str, body: PacketUpdateIn, user: User = _admin):
    schemas.validate_id(packet_id, "packet_id")
    with db.get_session() as s:
        pkt = s.execute(select(Packet).where(Packet.id == packet_id, Packet.company_id == user.company_id)).scalar_one_or_none()
        if not pkt:
            raise HTTPException(status_code=404, detail="Packet not found")
        if body.title is not None:
            pkt.title = body.title
        if body.category is not None:
            pkt.category = body.category
        if body.text is not None:
            pkt.text = body.text
            pkt.text_hash = ingestion.compute_text_hash(body.text)
        pkt.edited_by_human = True
        s.commit()
        return {"id": pkt.id, "title": pkt.title, "category": pkt.category, "text": pkt.text, "edited_by_human": True}


@router.delete("/packets/{packet_id}")
def delete_packet(packet_id: str, user: User = _admin):
    schemas.validate_id(packet_id, "packet_id")
    with db.get_session() as s:
        pkt = s.execute(select(Packet).where(Packet.id == packet_id, Packet.company_id == user.company_id)).scalar_one_or_none()
        if not pkt:
            raise HTTPException(status_code=404, detail="Packet not found")
        s.delete(pkt)
        s.commit()
    return {"ok": True}


@router.post("/manuals/{manual_id}/reprocess")
def reprocess_manual(manual_id: str, bg: BackgroundTasks, user: User = _admin):
    schemas.validate_id(manual_id, "manual_id")
    with db.get_session() as s:
        m = s.execute(select(Manual).where(Manual.id == manual_id, Manual.company_id == user.company_id)).scalar_one_or_none()
        if not m:
            raise HTTPException(status_code=404, detail="Manual not found")
        s.execute(
            delete(Packet).where(
                Packet.manual_id == manual_id,
                Packet.company_id == user.company_id,
                Packet.edited_by_human.is_(False),
            )
        )
        m.windows_done = 0
        m.status = "queued"
        m.error = ""
        s.commit()
    bg.add_task(ingestion.process_manual, manual_id)
    return {"id": manual_id, "status": "queued"}
