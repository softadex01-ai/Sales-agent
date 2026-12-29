"""Phase 3 Group 4: sales CSV upload, in-warranty, out-of-warranty, unknown & receipt fallback."""
from datetime import date

from app import warranty


def test_warranty_csv_and_checks(p3):
    cid = p3["ids"]["comp_a"]
    pid = p3["ids"]["prod_a"]

    csv_data = (
        "serial,model,sale_date,dealer\n"
        "SN-IN-001,INV-500,2026-06-01,Metro\n"
        "SN-OUT-001,INV-500,2023-01-01,Metro\n"
        "BAD,INV-500,not-a-date,Dealer\n"
    ).encode("utf-8")

    res = warranty.upload_sales_csv(cid, csv_data)
    assert res["added"] == 2
    assert len(res["errors"]) == 1

    today = date(2026, 12, 1)
    r_in = warranty.check_warranty(cid, pid, "SN-IN-001", today=today)
    assert r_in["status"] == "in_warranty"
    assert r_in["source"] == "sales_record"
    assert r_in["needs_human_verification"] is False

    r_out = warranty.check_warranty(cid, pid, "SN-OUT-001", today=today)
    assert r_out["status"] == "out_of_warranty"

    r_unk = warranty.check_warranty(cid, pid, "SN-MISSING", today=today)
    assert r_unk["status"] == "unknown"

    r_rec = warranty.check_warranty(cid, pid, "SN-MISSING", purchase_date="2026-09-01", date_source="receipt_photo", today=today)
    assert r_rec["status"] == "in_warranty"
    assert r_rec["source"] == "receipt_photo"
    assert r_rec["needs_human_verification"] is True
