"""Phase 2 Group 3: intent classification (>=85%) and top-4 packet retrieval (>=80%)."""
import json
import os
import shutil

from app import agent_pipeline, db, ingestion
from app.models import Manual


def test_intent_accuracy_and_top4_retrieval(p2):
    for fname in ("fridge_manual.txt", "led_tv_manual.txt"):
        src = os.path.join(p2["root"], "tests", "data", "manuals", fname)
        dst = p2["up_dir"] / fname
        shutil.copy(src, dst)
        with db.get_session() as s:
            m = Manual(
                company_id=p2["ids"]["comp_a"],
                product_id=p2["ids"]["prod_a"],
                filename_original=fname,
                stored_path=str(dst),
                status="queued",
            )
            s.add(m)
            s.commit()
            mid = m.id
        assert ingestion.process_manual(mid) == "done"

    eval_path = os.path.join(p2["root"], "tests", "data", "eval_questions.json")
    with open(eval_path, encoding="utf-8") as f:
        questions = json.load(f)

    intent_ok = 0
    retrieval_ok = 0
    retrieval_total = 0

    for item in questions:
        pred = agent_pipeline.classify_intent(item["q"])
        if pred["intent"] == item["intent"]:
            intent_ok += 1
        if item["lang"] == "en":
            retrieval_total += 1
            cats = agent_pipeline.INTENT_TO_CATEGORIES.get(pred["intent"], [])
            hits = agent_pipeline.retrieve_packets(
                p2["ids"]["comp_a"], p2["ids"]["prod_a"], cats, item["q"], k=4, min_score=0.05
            )
            if any(h["category"] == item["category"] for h in hits):
                retrieval_ok += 1

    intent_acc = intent_ok / len(questions)
    ret_acc = retrieval_ok / max(1, retrieval_total)
    assert intent_acc >= 0.85, f"Intent accuracy too low: {intent_acc:.2%}"
    assert ret_acc >= 0.80, f"Retrieval accuracy too low: {ret_acc:.2%}"
