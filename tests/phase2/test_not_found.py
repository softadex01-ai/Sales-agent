"""Phase 2 Group 5: out-of-scope question returns no hits and honest not-found reply."""
import os
import shutil

from app import agent_pipeline, db, ingestion
from app.models import Manual


def test_not_found_when_not_in_manual(p2):
    src = os.path.join(p2["root"], "tests", "data", "manuals", "fridge_manual.txt")
    dst = p2["up_dir"] / "fridge_nf.txt"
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
        mid = m.id
    ingestion.process_manual(mid)

    hits = agent_pipeline.retrieve_packets(
        p2["ids"]["comp_a"],
        p2["ids"]["prod_a"],
        ["warranty"],
        "quantum spacecraft warp drive fuel schedule",
        k=4,
        min_score=0.2,
    )
    assert hits == []
    reply = agent_pipeline.not_found_reply("en")
    assert "not covered" in reply.lower()
