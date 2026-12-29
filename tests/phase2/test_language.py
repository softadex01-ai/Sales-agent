"""Phase 2 Group 6: language detection and not-found responses match EN, Urdu, Roman Urdu."""
from app import agent_pipeline


def test_language_detection_and_replies():
    assert agent_pipeline.detect_language("What is the warranty period?") == "en"
    assert agent_pipeline.detect_language("Mera fridge ki warranty kitni hai?") == "roman_ur"
    assert agent_pipeline.detect_language("فریج کی وارنٹی کتنی ہے؟") == "ur"

    assert "manual" in agent_pipeline.not_found_reply("en").lower()
    assert "manual mein mojood nahi" in agent_pipeline.not_found_reply("roman_ur").lower()
    assert "مینوئل" in agent_pipeline.not_found_reply("ur")
