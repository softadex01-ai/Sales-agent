"""Phase 2 Group 4: prompt token budget trimming stays under hard limit."""
from app import agent_pipeline


def test_prompt_token_budget_trims_packets():
    base_rules = "System rules " * 50
    packets = [{"id": f"p{i}", "title": f"Topic {i}", "category": "warranty", "text": "x" * 2000} for i in range(10)]
    trimmed = agent_pipeline.trim_packets_to_budget(base_rules, packets, max_tokens=1500)
    assert len(trimmed) < len(packets)
    total_tokens = agent_pipeline.estimate_tokens(base_rules) + agent_pipeline.estimate_tokens(
        "\n---\n".join(p["text"] for p in trimmed)
    )
    assert total_tokens <= 1500
