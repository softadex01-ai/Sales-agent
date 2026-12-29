"""Phase 2 Group 2: job resumes cleanly without duplicate packets."""
from app import db, ingestion
from app.models import Manual, Packet


def test_resume_and_no_duplicates(p2):
    # Create a multi-page text file spanning >= 3 windows (>15,000 chars)
    long_text = (
        "# Warranty\nCompressor warranty is 10 years for FrostCool Pro. " + ("warranty details " * 250) + "\n"
        "# Installation\nPlace refrigerator on level floor with 10 cm clearance. " + ("install step " * 400) + "\n"
        "# Troubleshooting - Not Cooling\nCheck thermostat and condenser coils. " + ("cooling check " * 400) + "\n"
        "# Safety\nNever use sharp tools inside the freezer compartment. " + ("safety rule " * 400) + "\n"
    )
    dst = p2["up_dir"] / "multi.txt"
    dst.write_text(long_text, encoding="utf-8")

    with db.get_session() as s:
        m = Manual(
            company_id=p2["ids"]["comp_a"],
            product_id=p2["ids"]["prod_a"],
            filename_original="multi.txt",
            stored_path=str(dst),
            status="queued",
        )
        s.add(m)
        s.commit()
        mid = m.id

    # Stop midway after 1 window
    st1 = ingestion.process_manual(mid, stop_after_windows=1)
    assert st1 == "processing"
    with db.get_session() as s:
        m1 = s.get(Manual, mid)
        assert m1.windows_done == 1

    # Resume to completion
    st2 = ingestion.process_manual(mid)
    assert st2 == "done"
    with db.get_session() as s:
        count_after_resume = s.query(Packet).filter(Packet.manual_id == mid).count()

    # Re-run from window 0 (simulating duplicate upload processing) -> no duplicate packets
    with db.get_session() as s:
        m2 = s.get(Manual, mid)
        m2.windows_done = 0
        s.commit()
    ingestion.process_manual(mid)
    with db.get_session() as s:
        count_after_rerun = s.query(Packet).filter(Packet.manual_id == mid).count()
    assert count_after_rerun == count_after_resume
