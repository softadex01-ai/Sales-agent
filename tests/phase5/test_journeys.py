"""Phase 5 Group 2: end-to-end journeys (how-to, warranty ticket, paid service, escalation, photo)."""
from datetime import date

from app import agent_pipeline, agent_tools, db, photos, warranty
from app.models import Company, Customer, Product, Ticket


def test_five_core_journeys(tmp_path):
    db.reconfigure(f"sqlite:///{(tmp_path / 'journeys.db').as_posix()}")
    db.init()
    with db.get_session() as s:
        c = Company(slug="jco", name="Journey Co", api_key_hash="h", ticket_prefix="JRN")
        s.add(c)
        s.flush()
        p = Product(company_id=c.id, name="Fridge", model="F1", warranty_months=12)
        cust = Customer(company_id=c.id, channel="whatsapp", external_id="923001112223")
        s.add_all([p, cust])
        s.commit()
        cid, pid, cust_id = c.id, p.id, cust.id

    # 1. How-to intent
    assert agent_pipeline.classify_intent("How to install the fridge?")["intent"] == "installation"

    # 2. Warranty ticket journey
    warranty.upload_sales_csv(cid, b"serial,model,sale_date,dealer\nSN-W1,F1,2026-08-01,D1\nSN-O1,F1,2020-01-01,D1\n")
    assert warranty.check_warranty(cid, pid, "SN-W1", today=date(2026, 12, 1))["status"] == "in_warranty"
    agent_tools.execute_tool(cid, cust_id, "save_customer_details", {"name": "Ali", "phone": "03001234567", "address": "Street 1 Model Town", "city": "Lahore"})
    t1 = agent_tools.execute_tool(cid, cust_id, "create_ticket", {"type": "warranty_claim", "problem": "Not cooling", "confirmed": True})
    assert t1["ok"] is True

    # 3. Out-of-warranty paid service ticket
    assert warranty.check_warranty(cid, pid, "SN-O1", today=date(2026, 12, 1))["status"] == "out_of_warranty"
    t2 = agent_tools.execute_tool(cid, cust_id, "create_ticket", {"type": "paid_service", "problem": "Compressor noise", "confirmed": True})
    assert t2["ok"] is True

    # 4. Escalation ticket (complaint intent)
    assert agent_pipeline.classify_intent("I will go to consumer court for refund")["intent"] in ("complaint", "return")

    # 5. Photo journey
    png = b"\x89PNG\r\n\x1a\n" + b"img"
    res_photo = photos.analyze_photo(png, vision_fn=lambda p, m: {"kind": "serial_sticker", "serial": "SN-W1", "confidence": 0.95})
    assert warranty.check_warranty(cid, pid, res_photo["serial"], today=date(2026, 12, 1))["status"] == "in_warranty"

    with db.get_session() as s:
        assert s.query(Ticket).count() == 2
