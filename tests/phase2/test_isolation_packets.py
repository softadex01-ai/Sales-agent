"""Phase 2 Group 7: packet retrieval, edit, and delete are strictly isolated per company."""
from app import agent_pipeline, db
from app.models import Manual, Packet


def test_packet_isolation_across_companies(p2):
    with db.get_session() as s:
        m_a = Manual(
            company_id=p2["ids"]["comp_a"],
            product_id=p2["ids"]["prod_a"],
            filename_original="a.txt",
            stored_path="a.txt",
            status="done",
        )
        s.add(m_a)
        s.flush()
        p_a = Packet(
            company_id=p2["ids"]["comp_a"],
            product_id=p2["ids"]["prod_a"],
            manual_id=m_a.id,
            category="warranty",
            title="Alpha Secret Warranty",
            text="Alpha offers 99 years secret warranty coverage for VIP units.",
            text_hash="hash-alpha-unique",
            page_from=1,
            page_to=1,
        )
        s.add(p_a)
        s.commit()
        pkt_a_id = p_a.id

    # Company B retrieves zero Alpha packets for identical query
    b_hits = agent_pipeline.retrieve_packets(
        p2["ids"]["comp_b"], p2["ids"]["prod_b"], ["warranty"], "secret warranty coverage", k=4
    )
    assert all("Alpha" not in h["title"] for h in b_hits)
    assert b_hits == []

    # Company B admin cannot edit or delete Company A's packet
    client = p2["client"]
    assert client.patch(f"/packets/{pkt_a_id}", headers=p2["h_b"], json={"title": "Hijacked"}).status_code == 404
    assert client.delete(f"/packets/{pkt_a_id}", headers=p2["h_b"]).status_code == 404
