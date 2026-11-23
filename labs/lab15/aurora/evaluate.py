#!/usr/bin/env python3
"""Lab 15 -- Module 1's RAG evaluation, split so production stays sealed.  PROVIDED.

Two phases, run as two separate containers (see compose.airgap.yaml, profile `eval`):

  answer  INSIDE the air gap. Module 1's `answer_question` on the 45 golden
          questions, with whatever models the environment names (AIP_MODEL_*).
          Saves every answer, the retrieved context and Module 1's flags.
          No judge, no network: the same door the service uses, and no other.

  judge   OUTSIDE, deliberately. Module 1's own judge prompts (correctness,
          faithfulness) scored by one judge model (AIP_JUDGE) for every arm, so
          the API stack and the local stack are graded by the same examiner.

  report  Module 1's metrics, computed exactly as its Lab 4 `run_full` does.

Why the split: grading needs a strong judge, and the strongest available is an
API. Aurora's corpus is synthetic, so its answers may leave for grading. A real
client's would not -- then the judge must be local too, and you measure how
far a local judge agrees with the API one (stretch 2).

    python evaluate.py answer --tag local  --out /results/answers_local.json
    python evaluate.py judge  --in /results/answers_local.json
    python evaluate.py report --in /results/answers_local.json /results/answers_api.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def cmd_answer(a: argparse.Namespace) -> None:
    from aip.retrieval import format_context
    from aurora_ref.rag import answer_question, build_retriever
    from aurora_ref.search import load_questions

    import aip.config as C
    questions = load_questions(include_unanswerable=True)
    t0 = time.perf_counter()
    retriever = build_retriever()
    index_s = time.perf_counter() - t0
    rows = []
    for i, q in enumerate(questions, 1):
        s = time.perf_counter()
        try:
            ans = answer_question(q["question"], retriever)
            err = None
        except Exception as exc:  # noqa: BLE001 -- a failed question is data
            ans, err = None, f"{type(exc).__name__}: {exc}"
        ms = (time.perf_counter() - s) * 1000
        rows.append({
            "id": q["id"], "kind": q["kind"], "unanswerable": q["kind"] == "unanswerable",
            "question": q["question"], "gold": q["gold_answer"], "relevant": q["relevant_docs"],
            "answer": ans.text if ans else "", "refused": bool(ans and ans.refused),
            "partial": bool(ans and ans.partial), "citations_valid": bool(ans and ans.citations_valid),
            "repaired": bool(ans and ans.repaired), "error": err, "latency_ms": round(ms),
            "context": format_context(ans.hits) if ans else "",
            "retrieved": [h.doc_id for h in ans.hits] if ans else [],
        })
        print(f"  {i:>2}/{len(questions)} {q['id']} {ms / 1000:5.1f}s {'ERROR ' + err[:60] if err else ''}", flush=True)
    out = {"tag": a.tag, "models": dict(C.settings.models), "index_build_s": round(index_s, 1), "rows": rows}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"saved {len(rows)} answers -> {a.out}  (index built in {index_s:.1f}s)")


def cmd_judge(a: argparse.Namespace) -> None:
    import aip.config as C
    judge = os.environ.get("AIP_JUDGE", "gemini/gemini-3.5-flash")
    C.PROFILES["judge"] = {"SMALL": judge, "MAIN": judge, "LARGE": judge, "EMBED": ""}
    C.settings.profile = "judge"
    from aurora_ref.m1_evaluate import judge_correctness, judge_faithfulness

    for path in a.inp:
        d = json.loads(Path(path).read_text())
        for r in d["rows"]:
            if r.get("error"):
                r["faithfulness"] = r["correctness"] = None
                continue
            r["faithfulness"] = judge_faithfulness(r["answer"], r["context"])
            r["correctness"] = None if r["unanswerable"] else judge_correctness(r["question"], r["answer"], r["gold"])
        d["judge"] = judge
        Path(path).write_text(json.dumps(d, indent=1, ensure_ascii=False))
        print(f"judged {path} with {judge}")


def summary(d: dict) -> dict:
    rows = d["rows"]
    ans = [r for r in rows if not r["unanswerable"]]
    una = [r for r in rows if r["unanswerable"]]
    declined = [r for r in rows if r["refused"] or r["partial"]]
    faith = [r["faithfulness"] for r in rows if r.get("faithfulness") is not None]
    corr = [r["correctness"] for r in ans if r.get("correctness") is not None]
    lat = sorted(r["latency_ms"] for r in rows)
    return {
        "tag": d["tag"], "main": d["models"].get("MAIN"), "embed": d["models"].get("EMBED"),
        "errors": sum(bool(r.get("error")) for r in rows),
        "citation_validity": round(statistics.fmean(r["citations_valid"] for r in rows), 3),
        "faithfulness": round(statistics.fmean(faith), 3) if faith else None,
        "correctness": round(statistics.fmean(corr) / 2, 3) if corr else None,
        "unjudged": len(rows) - len(faith) + len(ans) - len(corr),
        "refusal_recall": round(sum(1 for r in una if r["refused"] or r["partial"]) / max(len(una), 1), 3),
        "refusal_precision": round(sum(1 for r in declined if r["unanswerable"]) / len(declined), 3) if declined else 1.0,
        "declines": len(declined),
        "cited_hit": round(statistics.fmean(bool(set(r["retrieved"]) & set(r["relevant"])) for r in ans
                                            if r["relevant"]), 3),
        "repair_rate": round(statistics.fmean(r["repaired"] for r in rows), 3),
        "p50_s": round(lat[len(lat) // 2] / 1000, 1), "p95_s": round(lat[int(len(lat) * 0.95) - 1] / 1000, 1),
        "index_build_s": d.get("index_build_s"),
    }


def cmd_report(a: argparse.Namespace) -> None:
    sums = [summary(json.loads(Path(p).read_text())) for p in a.inp]
    keys = [k for k in sums[0] if k not in ("tag",)]
    print(f"{'':<20}" + "".join(f"{s['tag']:>26}" for s in sums))
    for k in keys:
        print(f"{k:<20}" + "".join(f"{str(s[k]):>26}" for s in sums))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("answer")
    p.add_argument("--tag", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("judge")
    p.add_argument("--in", dest="inp", nargs="+", required=True)
    p = sub.add_parser("report")
    p.add_argument("--in", dest="inp", nargs="+", required=True)
    a = ap.parse_args()
    {"answer": cmd_answer, "judge": cmd_judge, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
