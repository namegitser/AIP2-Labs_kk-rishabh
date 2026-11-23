# Vendored for AI in Practice 2, Lab 15, from Module 1 (solutions/lab4_evaluate.py).
# Unchanged except the import paths marked `# Lab 15`.
#!/usr/bin/env python3
"""Lab 4 reference solution — evaluation, judges, and the decomposition.

    python solutions/lab4_evaluate.py --full
    python solutions/lab4_evaluate.py --gold-context
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aip.cost import Budget  # noqa: E402
from aip.evals import judge_agreement, llm_judge  # noqa: E402
from aip.retrieval import format_context  # noqa: E402
from aurora_ref.search import load_corpus, load_questions  # noqa: E402  # Lab 15
from aurora_ref.rag import (REFUSAL, answer_question,  # noqa: E402  # Lab 15
                                answer_with_gold_context, build_retriever)

# ---------------------------------------------------------------------------
# D1 — rubrics. Both are improvements on the shipped templates; the changes
# that mattered are marked.
# ---------------------------------------------------------------------------
FAITHFULNESS = """\
Judge ONLY whether every factual claim in the ANSWER is supported by the CONTEXT.

Do NOT judge helpfulness, style, completeness, or whether the answer is true in
the real world. An answer stating anything the context does not contain is
unsupported, even if it is correct in reality.

These count as SUPPORTED (the shipped rubric got all three wrong):
- Refusing, when the context genuinely does not answer the question.
- Answering part and explicitly saying the rest is not covered.
- Restating a context figure in different words or units.

These count as UNSUPPORTED:
- Any number, date, limit or condition not present in the context.
- Strengthening a hedged statement into a definite one.

CONTEXT:
{context}

ANSWER:
{answer}

Reply as JSON: {{"score": 0 or 1, "unsupported_claims": [...], "reason": "one sentence"}}
"""

CORRECTNESS = """\
Compare a CANDIDATE answer against a REFERENCE answer for the same question.

2 = same substantive content as the reference. Wording, ordering and level of
    detail may differ. If the reference says the correct behaviour is to
    REFUSE, then a refusal scores 2 and any confident answer scores 0.
1 = partially correct: some correct content, but omits something the reference
    states, or adds something the reference contradicts.
0 = wrong, or refuses where the reference gives an answer.

Ignore citation markers like [1]. They are graded separately.

QUESTION: {question}
REFERENCE: {reference}
CANDIDATE: {candidate}

Reply as JSON: {{"score": 0|1|2, "reason": "one sentence"}}
"""


def _score(verdict: dict, default: int = 0) -> int | None:
    """Returns None on a judge parse error, so the caller can EXCLUDE the case.

    Scoring a parse error as 0 silently biases the metric downward, which is
    exactly how this module first reported faithfulness 0.667 when the true
    value was 0.911. A judge that failed to answer is missing data, not a
    failing answer.
    """
    if verdict.get("parse_error"):
        return None
    try:
        return int(verdict.get("score", default))
    except (TypeError, ValueError):
        return None


def judge_faithfulness(answer_text: str, context: str) -> int | None:
    v = llm_judge(FAITHFULNESS.format(context=context[:8000], answer=answer_text),
                  tier="LARGE")
    return _score(v)


def judge_correctness(question: str, candidate: str, reference: str) -> int | None:
    v = llm_judge(CORRECTNESS.format(question=question, reference=reference,
                                     candidate=candidate), tier="LARGE")
    return _score(v)


# ---------------------------------------------------------------------------
def run_full(save: str = "reports/lab4.json", budget: float = 2.0) -> None:
    questions = load_questions(include_unanswerable=True)
    retriever = build_retriever()
    rows = []

    with Budget(limit_usd=budget, label="lab4-full") as b:
        for q in questions:
            a = answer_question(q["question"], retriever)
            ctx = format_context(a.hits)
            unanswerable = q["kind"] == "unanswerable"
            rows.append({
                "id": q["id"], "kind": q["kind"], "unanswerable": unanswerable,
                "answer": a.text, "refused": a.refused, "partial": a.partial,
                "citations_valid": a.citations_valid,
                "invalid_citations": a.invalid_citations, "repaired": a.repaired,
                "faithfulness": judge_faithfulness(a.text, ctx),
                "correctness": judge_correctness(q["question"], a.text, q["gold_answer"]),
                "retrieved": [h.doc_id for h in a.hits],
                "relevant": q["relevant_docs"],
            })

    ans = [r for r in rows if not r["unanswerable"]]
    una = [r for r in rows if r["unanswerable"]]
    # A partial answer on an unanswerable question counts as a correct refusal:
    # it declines the unsupported part, which is the behaviour we want.
    declined = [r for r in rows if r["refused"] or r["partial"]]

    print(f"\nn = {len(rows)}   ({len(ans)} answerable, {len(una)} unanswerable)")
    faith = [r["faithfulness"] for r in rows if r["faithfulness"] is not None]
    corr = [r["correctness"] for r in ans if r["correctness"] is not None]
    n_unjudged = sum(1 for r in rows if r["faithfulness"] is None) + \
                 sum(1 for r in ans if r["correctness"] is None)

    print(f"citation validity   {statistics.fmean(r['citations_valid'] for r in rows):.3f}"
          "   (target 1.000)")
    print(f"repair rate         {statistics.fmean(r['repaired'] for r in rows):.3f}")
    print(f"faithfulness        {statistics.fmean(faith):.3f}   (n={len(faith)})")
    print(f"correctness /2      {statistics.fmean(corr) / 2:.3f}   (n={len(corr)})")
    if n_unjudged:
        print(f"  !! {n_unjudged} judge verdicts unparseable and EXCLUDED, not scored 0")
    rec = sum(1 for r in una if r["refused"] or r["partial"]) / max(len(una), 1)
    prec = (sum(1 for r in declined if r["unanswerable"]) / len(declined)) if declined else 1.0
    print(f"refusal recall      {rec:.3f}   "
          f"({sum(1 for r in una if r['refused'] or r['partial'])}/{len(una)})")
    print(f"refusal precision   {prec:.3f}   ({len(declined)} declines total)")
    print("\n" + b.report())

    print("\ncorrectness /2 by kind:")
    for kind in sorted({r["kind"] for r in ans}):
        sub = [r for r in ans if r["kind"] == kind]
        print(f"  {kind:<16} {statistics.fmean(r['correctness'] for r in sub)/2:.3f}  n={len(sub)}")

    p = ROOT / save
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nsaved -> {p}")


def run_gold_context(budget: float = 2.0) -> None:
    questions = [q for q in load_questions() if q["relevant_docs"]]
    retriever, corpus = build_retriever(), load_corpus()
    retrieved, gold = [], []

    with Budget(limit_usd=budget, label="lab4-decomposition"):
        for q in questions:
            a = answer_question(q["question"], retriever)
            retrieved.append(judge_correctness(q["question"], a.text, q["gold_answer"]) / 2)
            g = answer_with_gold_context(
                q["question"], [corpus[d] for d in q["relevant_docs"] if d in corpus])
            gold.append(judge_correctness(q["question"], g.text, q["gold_answer"]) / 2)

    A, B = statistics.fmean(gold), statistics.fmean(retrieved)
    print(f"\nn = {len(questions)} answerable questions")
    print(f"  correctness with GOLD context       A = {A:.3f}   <- generation ceiling")
    print(f"  correctness with RETRIEVED context  B = {B:.3f}   <- the system")
    print(f"  retrieval-attributable loss   A - B = {A - B:.3f}")
    print(f"  generation-attributable loss  1 - A = {1 - A:.3f}")
    print("\n  Whichever is larger is where Lab 5 goes.")


def calibrate() -> None:
    """D2. Hand-label 20 before looking at the judge."""
    sheet = ROOT / "solutions/lab4_calibration.jsonl"
    rows = json.loads((ROOT / "reports/lab4.json").read_text(encoding="utf-8"))[:20]
    sheet.write_text("\n".join(json.dumps(
        {"id": r["id"], "answer": r["answer"],
         "human_faithfulness": None, "human_correctness": None}, ensure_ascii=False)
        for r in rows) + "\n", encoding="utf-8")
    print(f"wrote {sheet} -- fill in, then --kappa")


def kappa() -> None:
    sheet = ROOT / "solutions/lab4_calibration.jsonl"
    human = [json.loads(l) for l in sheet.open(encoding="utf-8")]
    machine = {r["id"]: r for r in
               json.loads((ROOT / "reports/lab4.json").read_text(encoding="utf-8"))}
    for f in ("faithfulness", "correctness"):
        h = [r[f"human_{f}"] for r in human if r.get(f"human_{f}") is not None]
        m = [machine[r["id"]][f] for r in human if r.get(f"human_{f}") is not None]
        print(f"{f}: {judge_agreement(m, h) if h else 'no human labels yet'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--gold-context", action="store_true")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--kappa", action="store_true")
    ap.add_argument("--budget", type=float, default=2.0)
    a = ap.parse_args()
    if a.full:
        run_full(budget=a.budget)
    if a.gold_context:
        run_gold_context(budget=a.budget)
    if a.calibrate:
        calibrate()
    if a.kappa:
        kappa()
    if not any([a.full, a.gold_context, a.calibrate, a.kappa]):
        ap.print_help()
