"""Warranty verification and sales CSV ingestion."""
import csv
import io
import re
from datetime import date, timedelta

from sqlalchemy import select

from . import db
from .models import Product, SalesRecord

_SERIAL_RE = re.compile(r"^[A-Za-z0-9\-_]{3,64}$")
MAX_CSV_ROWS = 50000


def parse_iso_date(value: str) -> date | None:
    try:
        return date.fromisoformat((value or "").strip())
    except ValueError:
        return None


def upload_sales_csv(company_id: str, raw_bytes: bytes) -> dict:
    """Validate and store sales records CSV (serial,model,sale_date,dealer)."""
    text = raw_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    added = 0
    errors = []

    with db.get_session() as s:
        for idx, row in enumerate(reader, start=2):
            if idx - 1 > MAX_CSV_ROWS:
                errors.append({"row": idx, "error": "Row limit exceeded"})
                break
            serial = (row.get("serial") or "").strip().upper()
            model = (row.get("model") or "").strip()[:128]
            sale_date_str = (row.get("sale_date") or "").strip()
            dealer = (row.get("dealer") or "").strip()[:200]

            if not _SERIAL_RE.fullmatch(serial):
                errors.append({"row": idx, "error": "Invalid serial"})
                continue
            if not parse_iso_date(sale_date_str):
                errors.append({"row": idx, "error": "Invalid sale_date (use YYYY-MM-DD)"})
                continue

            existing = s.execute(
                select(SalesRecord).where(SalesRecord.company_id == company_id, SalesRecord.serial == serial)
            ).scalar_one_or_none()
            if existing:
                existing.model = model
                existing.sale_date = sale_date_str
                existing.dealer = dealer
            else:
                s.add(
                    SalesRecord(
                        company_id=company_id,
                        serial=serial,
                        model=model,
                        sale_date=sale_date_str,
                        dealer=dealer,
                    )
                )
            added += 1
        s.commit()

    return {"added": added, "errors": errors}


def check_warranty(
    company_id: str,
    product_id: str | None,
    serial: str | None,
    purchase_date: str | None = None,
    date_source: str = "customer_stated",
    today: date | None = None,
) -> dict:
    """Check warranty status from company sales records or fallback receipt/stated date."""
    ref_today = today or date.today()
    warranty_months = 12

    with db.get_session() as s:
        if product_id:
            prod = s.execute(
                select(Product).where(Product.id == product_id, Product.company_id == company_id)
            ).scalar_one_or_none()
            if prod:
                warranty_months = int(prod.warranty_months or 12)

        norm_serial = (serial or "").strip().upper()
        if norm_serial:
            rec = s.execute(
                select(SalesRecord).where(SalesRecord.company_id == company_id, SalesRecord.serial == norm_serial)
            ).scalar_one_or_none()
            if rec:
                sale_dt = parse_iso_date(rec.sale_date)
                if sale_dt:
                    end_dt = sale_dt + timedelta(days=warranty_months * 30)
                    return {
                        "status": "in_warranty" if ref_today <= end_dt else "out_of_warranty",
                        "source": "sales_record",
                        "sale_date": sale_dt.isoformat(),
                        "warranty_end": end_dt.isoformat(),
                        "needs_human_verification": False,
                    }

    if purchase_date:
        dt = parse_iso_date(purchase_date)
        if dt:
            end_dt = dt + timedelta(days=warranty_months * 30)
            src = date_source if date_source in ("receipt_photo", "customer_stated") else "customer_stated"
            return {
                "status": "in_warranty" if ref_today <= end_dt else "out_of_warranty",
                "source": src,
                "sale_date": dt.isoformat(),
                "warranty_end": end_dt.isoformat(),
                "needs_human_verification": True,
            }

    return {
        "status": "unknown",
        "source": "none",
        "sale_date": "",
        "warranty_end": "",
        "needs_human_verification": True,
    }
