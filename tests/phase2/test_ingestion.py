"""Phase 2 Group 1: manual becomes categorized packets with valid lengths and page ranges."""
import os
import shutil

from app import db, ingestion
from app.models import Manual, Packet


def test_sample_manual_ingestion(p2):
    src = os.path.join(p2["root"], "tests", "data", "manuals", "fridge_manual.txt")
    dst = p2["up_dir"] / "fridge.txt"
    shutil.copy(src, dst)

    with db.get_session() as s:
        m = Manual(
            company_id=p2["ids"]["comp_a"],
            product_id=p2["ids"]["prod_a"],
            filename_original="fridge_manual.txt",
            stored_path=str(dst),
            status="queued",
        )
        s.add(m)
        s.commit()
        manual_id = m.id

    status = ingestion.process_manual(manual_id)
    assert status == "done"

    with db.get_session() as s:
        pkts = s.query(Packet).filter(Packet.manual_id == manual_id).all()
    assert len(pkts) >= 7
    cats = {p.category for p in pkts}
    assert {"warranty", "returns", "installation", "troubleshooting", "safety"}.issubset(cats)
    for p in pkts:
        assert p.title.strip()
        assert p.text.strip()
        assert len(p.text) <= 1200
        assert 1 <= p.page_from <= p.page_to
