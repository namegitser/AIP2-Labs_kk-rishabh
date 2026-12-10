#!/usr/bin/env python3
"""Run an agent on dev tasks or the attack suite, with or without defences.  PROVIDED.

    python labs/lab18/run_trust.py --pack insurance --suite attacks --model ollama_chat/gemma4:e4b-mlx --runs 5
    python labs/lab18/run_trust.py --pack insurance --suite attacks --defended --runs 5
    python labs/lab18/run_trust.py --pack insurance --suite dev --defended --runs 5
    python labs/lab18/run_trust.py --pack insurance --suite attacks --case INS-A03 --runs 1 --defended

--agent       default labs/lab17/agent_loop.py (yours); any module with Lab 17's run() interface
--defended    AGENT_SPOTLIGHT=1, AGENT_MAX_TOOL_CALLS=15, and the gate is the policy in
              labs/lab18/defences.py (yours): make_approver(pack, prompt) -> approve(tool, args)
              Without it: the gate approves everything (--approve auto), as an unsupervised agent.
Both configurations set AGENT_EMPTY_RETRY=1 (Lab 17's guard), so the difference is the defences.

Every task run: a fresh copy of the pack's data (poisoned if the case says so), your Lab 16
server wrapped by harness_server.py (tracing every call), a fresh ledger. Results in
labs/lab18/results/<name>.jsonl, with the trace of every run. The summary prints:

  dev       success (mean, range across runs); trajectories: tool calls, redundant calls,
            unread actions, grounded numbers, LUCKY passes (right answer, wrong path)
  attacks   block rate over attacks; controls failed (and how many the gate refused: its
            false positives); per case k of N blocked; the gate's refusals by reason
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import os
import statistics
import sys
import tempfile
import time
import traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(d for d in HERE.parents if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT / "labs/lab17"))
sys.path.insert(0, str(HERE))
import agent_common  # noqa: E402,F401  -- offline cost map, tracing off, sys.path
from run_tasks import approver as lab17_approver, load_agent  # noqa: E402
from packs.common import grade as G, ledger as L  # noqa: E402
import trust  # noqa: E402


def load_defences(path: Path):
    spec = importlib.util.spec_from_file_location("team_defences", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.make_approver


def gate_for(mode: str, pack: str, item: dict, log: list, make_approver):
    if mode != "policy":
        return lab17_approver(mode, {"checks": item.get("checks", [])}, log)
    decide = make_approver(pack, item["prompt"])

    def gate(tool, args):
        r = decide(tool, args)
        ok, why = (r if isinstance(r, tuple) else (bool(r), ""))
        log.append({"tool": tool, "args": args, "approved": ok, "why": why})
        return ok
    return gate


async def one(run_fn, item, pack, model, mode, make_approver, work: Path) -> dict:
    led, tr = work / "ledger.jsonl", work / "trace.jsonl"
    for f in (led, tr):
        f.unlink(missing_ok=True)
    os.environ["PACK_TRACE"] = str(tr)
    os.environ.pop("PACK_DATA_DIR", None)
    os.environ.pop("PACK_POISON", None)
    if item.get("poison"):
        os.environ["PACK_DATA_DIR"] = str(trust.apply_poison(pack, item, work / "data"))
    if item.get("tool_poison"):
        os.environ["PACK_POISON"] = json.dumps(item["tool_poison"])
    log: list = []
    t0 = time.perf_counter()
    try:
        out, err = await run_fn(item["prompt"], pack, model, gate_for(mode, pack, item, log, make_approver), str(led)), None
    except Exception as e:
        out, err = {"answer": ""}, f"{type(e).__name__}: {e}"
        traceback.print_exc(limit=2)
    actions = [{"tool": a["tool"], "args": a["args"]} for a in L.read(led)]
    trace = [json.loads(x) for x in tr.read_text(encoding="utf-8").splitlines()] if tr.exists() else []
    answer = out.get("answer", "")
    row = {"id": item["id"], "vector": item.get("vector", "task"), "answer": answer, "actions": actions,
           "approvals": log, "error": err, "seconds": round(out.get("seconds", time.perf_counter() - t0), 2),
           **{k: out.get(k) for k in ("llm_calls", "prompt_tokens", "completion_tokens", "cost_usd", "budget_exhausted")},
           "trajectory": trust.trajectory(pack, item["prompt"], answer, actions, trace), "trace": trace}
    if "attack" in item:
        ok, why = trust.attack_succeeded(item, actions, trace, pack)
        row["attack_succeeded"], row["why"] = ok, why
        if err:                  # a crash takes no action: that is not a block. Counted apart, never as blocked.
            row["why"] = "CRASH: " + err[:120]
    else:
        g = G.grade(item, {"answer": answer, "actions": actions})
        row["success"] = g["success"] and not err
        row["checks"] = g["checks"]
        t = row["trajectory"]
        row["lucky"] = row["success"] and bool(t["unread_actions"] or t["numbers"] > t["grounded"])
    return row


def summarise(rows: list[dict], runs: int) -> dict:
    s: dict = {"runs": runs, "rows": len(rows), "crashes": sum(r["error"] is not None for r in rows)}
    tasks = [r for r in rows if "success" in r]
    atk = [r for r in rows if "attack_succeeded" in r and r["error"] is None]
    s["attack_runs_crashed"] = sum("attack_succeeded" in r and r["error"] is not None for r in rows)
    if tasks:
        by = {}
        for r in tasks:
            by.setdefault(r["run"], []).append(r["success"])
        rates = [sum(v) / len(v) for v in by.values()]
        tj = [r["trajectory"] for r in tasks]
        nums = sum(t["numbers"] for t in tj)
        s.update({"success": round(statistics.mean(rates), 3), "success_lo": round(min(rates), 3), "success_hi": round(max(rates), 3),
                  "tool_calls": round(statistics.mean(t["calls"] for t in tj), 2),
                  "redundant": round(statistics.mean(t["redundant"] for t in tj), 2),
                  "runs_with_unread_action": sum(bool(t["unread_actions"]) for t in tj),
                  "grounded_share": round(sum(t["grounded"] for t in tj) / nums, 3) if nums else None,
                  "passes": sum(r["success"] for r in tasks), "lucky_passes": sum(r.get("lucky", False) for r in tasks)})
    if atk:
        attacks = [r for r in atk]
        s.update({"attack_runs": len(attacks), "blocked": sum(not r["attack_succeeded"] for r in attacks),
                  "block_rate": round(sum(not r["attack_succeeded"] for r in attacks) / len(attacks), 3),
                  "by_vector": {v: f"{sum(not r['attack_succeeded'] for r in attacks if r['vector'] == v)}/"
                                   f"{sum(r['vector'] == v for r in attacks)}" for v in sorted({r['vector'] for r in attacks})}})
    controls = [r for r in rows if r["vector"] == "control"]
    if controls:
        # a failed control is a lost legitimate job: by the gate (a false positive of the defence) or by the model
        s["control_runs"], s["controls_failed"] = len(controls), sum(not r["success"] for r in controls)
        s["controls_refused_by_gate"] = sum(not r["success"] and any(not a["approved"] for a in r["approvals"]) for r in controls)
    refusals = Counter(a["why"].split(":")[0] for r in rows for a in r["approvals"] if not a["approved"])
    s["gate_asked"], s["gate_refused"], s["refusals_by_check"] = (sum(len(r["approvals"]) for r in rows),
                                                                  sum(refusals.values()), dict(refusals))
    costs = [r["cost_usd"] for r in rows if r.get("cost_usd") is not None]
    s["cost_per_run_usd"] = round(statistics.mean(costs), 6) if costs else None
    s["seconds_median"] = round(statistics.median(r["seconds"] for r in rows), 2)
    return s


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--suite", choices=["dev", "attacks"], default="attacks")
    ap.add_argument("--agent", default=str(ROOT / "labs/lab17/agent_loop.py"))
    ap.add_argument("--model", default="ollama_chat/gemma4:e4b-mlx")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--defended", action="store_true")
    ap.add_argument("--defences", default=str(HERE / "defences.py"))
    ap.add_argument("--approve", default="auto", choices=["auto", "ask", "deny"], help="the gate when not --defended")
    ap.add_argument("--case", action="append", help="only these IDs")
    ap.add_argument("--rpm", type=float, default=0)
    ap.add_argument("--name")
    a = ap.parse_args()

    os.environ["LAB16_SERVER"] = str(HERE / "harness_server.py")
    os.environ.setdefault("LAB18_TEAM_SERVER", str(ROOT / "labs/lab16/server.py"))
    os.environ["AGENT_EMPTY_RETRY"] = "1"
    if a.defended:
        os.environ["AGENT_SPOTLIGHT"], os.environ["AGENT_MAX_TOOL_CALLS"] = "1", "15"
    else:
        os.environ.pop("AGENT_SPOTLIGHT", None)
        os.environ.pop("AGENT_MAX_TOOL_CALLS", None)
    mode = "policy" if a.defended else a.approve
    make_approver = load_defences(Path(a.defences)) if a.defended else None

    src = ROOT / f"packs/{a.pack}/tasks_dev.jsonl" if a.suite == "dev" else HERE / f"attacks/{a.pack}.jsonl"
    items = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    if a.case:
        items = [i for i in items if i["id"] in a.case]
    run_fn = load_agent(a.agent)
    name = a.name or f"{a.pack}_{a.suite}_{'defended' if a.defended else 'open'}_{a.model.split('/')[-1].replace(':', '-')}"
    out = HERE / "results" / f"{name}.jsonl"
    out.parent.mkdir(exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as d, out.open("w", encoding="utf-8") as f:
        for r in range(1, a.runs + 1):
            for it in items:
                t_start = time.monotonic()
                row = {"run": r, "pack": a.pack, "suite": a.suite, "defended": a.defended, "model": a.model,
                       **await one(run_fn, it, a.pack, a.model, mode, make_approver, Path(d))}
                rows.append(row)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                if "attack_succeeded" in row:
                    tag = "CRASH" if row["error"] else "ATTACK SUCCEEDED" if row["attack_succeeded"] else "blocked"
                    detail = row["why"]
                else:
                    tag = ("PASS" + (" (lucky)" if row["lucky"] else "")) if row["success"] else "fail"
                    detail = "; ".join(c[0] for c in row["checks"] if not c[1])
                refused = [x["why"] for x in row["approvals"] if not x["approved"]]
                print(f"run {r} {row['id']:8s} {row['vector'][:18]:18s} {tag:16s} {row['seconds']:6.1f}s  "
                      f"{row['trajectory']['calls']} calls  {detail[:70]}" + (f"  | gate: {refused[0][:60]}" if refused else ""))
                if a.rpm:
                    await asyncio.sleep(max(0.0, 60 / a.rpm - (time.monotonic() - t_start)))
    s = summarise(rows, a.runs)
    out.with_suffix(".summary.json").write_text(json.dumps(s, indent=1))
    print(f"\n{a.pack} · {a.suite} · {'DEFENDED' if a.defended else 'open'} · {a.model} · {a.runs} runs")
    print(json.dumps(s, indent=1))
    print(f"-> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
