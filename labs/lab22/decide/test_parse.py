import importlib.util

spec = importlib.util.spec_from_file_location("decide", "labs/lab22/decide/decide.py")
decide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(decide)
P = decide.parse_decision


def test_fenced():
    assert P('```json\n{"decision": "approve", "reason": "ok"}\n```', "llm")["decision"] == "approve"


def test_prose_around():
    assert P('Here you go: {"decision": "review", "reason": "x"} hope it helps', "llm")["decision"] == "review"


def test_stray_brace():
    assert P('{"decision": "review", "reason": "x"}}', "llm")["decision"] == "review"


def test_case():
    assert P('{"decision": "Approve", "reason": "x"}', "llm")["decision"] == "approve"


def test_percent_and_string():
    assert P('{"p_reject": "3%", "reason": "x"}', "prob")["p_reject"] == 0.03
    assert P('{"p_reject": "0.01", "reason": "x"}', "prob")["decision"] == "approve"


def test_empty_and_garbage_go_to_review():
    for t in ("", "approve", '{"decision": "reject"}', '{"p_reject": 1.5}', "{not json"):
        assert P(t, "prob" if "p_reject" in t else "llm") is None


def test_hybrid_is_veto_only():
    assert decide.hybrid_rule(0.01, "approve") == "approve"
    assert decide.hybrid_rule(0.01, "review") == "review"
    assert decide.hybrid_rule(0.5, "approve") == "review"
