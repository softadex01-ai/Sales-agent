"""Phase 5 Group 4: provider failures always degrade gracefully to polite fallback + escalation."""
from app import agent, config, db, kb, llm, memory, security, tenants
from app.models import Company


def test_provider_failure_degrades_gracefully(tmp_path, monkeypatch):
    db.reconfigure(f"sqlite:///{(tmp_path / 'fail.db').as_posix()}")
    db.init()
    tenants.clear_cache()

    with db.get_session() as s:
        s.add(Company(slug="fco", name="Fail Co", api_key_hash=security.hash_api_key("k"), status="active"))
        s.commit()

    monkeypatch.setattr(kb, "search", lambda *a, **kw: [])
    monkeypatch.setattr(memory, "recall", lambda *a, **kw: [])
    monkeypatch.setattr(memory, "remember", lambda *a, **kw: None)
    monkeypatch.setattr(memory, "maybe_update_facts", lambda *a, **kw: None)
    monkeypatch.setattr(config, "MAX_LLM_CALLS_PER_MESSAGE", 2)

    # Simulate all providers returning None (rate limited / timed out)
    monkeypatch.setattr(llm, "chat_json", lambda *a, **kw: None)
    res_none = agent.handle_message("fco", "c1", "help me", "api")
    assert res_none["reply"] == agent.FALLBACK
    assert res_none["escalate"] is True

    # Simulate empty reply dict
    monkeypatch.setattr(llm, "chat_json", lambda *a, **kw: {"reply": "", "escalate": False, "sentiment": "neutral", "summary": ""})
    res_empty = agent.handle_message("fco", "c1", "help again", "api")
    assert res_empty["reply"] == agent.FALLBACK
    assert res_empty["escalate"] is True
