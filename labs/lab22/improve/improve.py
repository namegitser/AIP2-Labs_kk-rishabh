#!/usr/bin/env python3
"""Lab 22 Part B -- a self-improving extractor.  STARTER: two TODOs, the rest provided.

Does a loop that rewrites its own prompt from its failures really get better,
or does it learn the dev set?  This is the reflection / prompt-optimisation
pattern (Reflexion; DSPy and GEPA do it with more machinery) written out by
hand so that every step is visible:

    score the prompt on dev  ->  collect the field-level failures
    -> show them, with the annotation rules, to an optimiser model
    -> it proposes a revised system prompt  ->  score that on dev
    -> keep it only if the acceptance rule says so  ->  repeat
    -> finally, score round 0 and the winner ONCE on the held-out test split.

Run it like Lab 14's harness: on the host, with YOUR MODULE 1 environment,
from your Module 1 repo (the course container has no litellm and no Ollama):

    cd ~/path/to/your-module1-repo
    .venv/bin/python ~/path/to/aip2-team-repo/labs/lab22/improve/improve.py \\
        --model ollama/granite4:latest --optimiser ollama/qwen3.5:9b --opt-no-think \\
        --rounds 5 --save reports/lab22/improve_run1.json

Nothing in Module 1 changes. The extractor is Module 1's Lab 1 `extract_c`,
called exactly as Lab 14 calls it; the only thing the loop changes is the
module's SYSTEM_PROMPT (extract_c reads it at call time). The JSON schema and
its field descriptions are NOT touched. Scoring is Module 1's `run_eval` with
Module 1's metric, so a round-0 number here is a Lab 14 number.

    --select dev     feedback AND acceptance on all 60 dev tickets (the naive loop)
    --select split   failures shown from one half of dev, acceptance judged on the
                     other half (a fixed, language-stratified split)
    --mode append    (default) Module 1's prompt stays; the optimiser maintains a short
                     list of extra rules appended to it
    --mode rewrite   the optimiser rewrites the whole system prompt (measured worse: it
                     paraphrases away the decisive tests -- see CODE_GUIDE.md §5)
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import random
import re
import statistics
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--module1", default=".", help="your Module 1 repo (default: the current folder)")
ap.add_argument("--model", required=True, help="the extractor, e.g. ollama/granite4:latest")
ap.add_argument("--no-think", action="store_true", help="extractor: think=False (thinking models)")
ap.add_argument("--ctx", type=int, default=8192, help="extractor num_ctx (Lab 14 used 8192)")
ap.add_argument("--optimiser", default="", help="the model that rewrites the prompt (default: --model)")
ap.add_argument("--opt-no-think", action="store_true", help="optimiser: think=False")
ap.add_argument("--opt-ctx", type=int, default=16384, help="optimiser num_ctx")
ap.add_argument("--opt-temperature", type=float, default=0.7)
ap.add_argument("--extractor", default="solutions.lab1_extract",
                help="labs.lab1.extract for your own Lab 1")
ap.add_argument("--rounds", type=int, default=5)
ap.add_argument("--show", type=int, default=12, help="failing tickets shown to the optimiser per round")
ap.add_argument("--select", choices=["dev", "split"], default="dev")
ap.add_argument("--mode", choices=["append", "rewrite"], default="append",
                help="append: the optimiser edits a list of extra rules under Module 1's prompt; "
                     "rewrite: it rewrites the whole system prompt")
ap.add_argument("--seed", type=int, default=1, help="which failures are shown; the optimiser's sampling")
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--no-test", action="store_true", help="skip the final test-split scoring")
ap.add_argument("--save", default="")
a = ap.parse_args()

# Same set-up as labs/lab14/harness.py, for the same reasons (see its comments).
os.environ["AIP_CACHE"] = "0"
os.environ.setdefault("AIP_TIMEOUT_S", "600")      # an optimiser call can take minutes
M1 = Path(a.module1).resolve()
if not (M1 / "aip" / "config.py").exists():
    sys.exit(f"{M1} is not a Module 1 repo (no aip/config.py). Run from it, or pass --module1.")
sys.path.insert(0, str(M1))
import aip.config as C  # noqa: E402

OPT = a.optimiser or a.model
C.PROFILES["lab22"] = {"SMALL": a.model, "MAIN": a.model, "LARGE": a.model,
                       "EMBED": C.PROFILES["ollama"]["EMBED"]}
C.settings.profile = "lab22"
C.FREE_PREFIXES = tuple({*C.FREE_PREFIXES, "lm_studio/"})

import litellm  # noqa: E402
litellm.drop_params = True   # Lab 22 team: Gemini rejects `seed` (UnsupportedParamsError, measured); drop it


def _options(model: str, no_think: bool, ctx: int) -> dict:
    o: dict = {}
    if no_think:
        o.update({"think": False} if model.startswith("ollama/")
                 else {"extra_body": {"reasoning_effort": "none"}})
    if ctx and model.startswith("ollama/"):
        o["num_ctx"] = ctx
    return o


# Options per model. If the optimiser IS the extractor, one context size for both:
# a different num_ctx on alternate calls makes Ollama reload the model every time.
OPTIONS = {OPT: _options(OPT, a.opt_no_think, a.opt_ctx),
           a.model: _options(a.model, a.no_think, max(a.ctx, a.opt_ctx) if OPT == a.model else a.ctx)}
_completion = litellm.completion
litellm.completion = lambda *args, **kw: _completion(*args, **{**OPTIONS.get(kw.get("model"), {}), **kw})

from aip.evals import load_cases, run_eval  # noqa: E402
from aip.llm import chat  # noqa: E402
from labs.lab1.run_eval import GRADED_FIELDS, make_metric  # noqa: E402

X = importlib.import_module(a.extractor)          # Module 1's Lab 1 module; we swap X.SYSTEM_PROMPT
PROMPT_0 = X.SYSTEM_PROMPT
LESSONS_HEADER = "\n\nAdditional rules, learned from past errors (they refine the rules above):\n"


def compose(editable: str) -> str:
    """The system prompt the extractor sees, from the text the optimiser edits."""
    if a.mode == "rewrite":
        return editable
    return PROMPT_0 + (LESSONS_HEADER + editable if editable.strip() else "")
MODEL_FIELDS = ["category", "urgency", "sentiment", "product", "language", "escalate"]
#   escalate is computed in code from urgency, so an urgency error shows up twice.
#   policy_number and contains_pii are regex (Part C of Module 1's Lab 1): no prompt can move them.
RULES = (M1 / "data/README.md").read_text(encoding="utf-8")
RULES = RULES[RULES.index("## Annotation guidelines"):RULES.index("## Known limitations")].strip()

DEV = load_cases(M1 / "data/eval/extraction_dev.jsonl")
TEST = load_cases(M1 / "data/eval/extraction_test.jsonl")
LANG = {c.id: c.expected["language"] for c in DEV + TEST}
TEXT = {c.id: c.input for c in DEV + TEST}
GOLD = {c.id: c.expected for c in DEV + TEST}

# A fixed half/half split of dev, stratified by language (seed 0 whatever --seed is),
# so that runs with different seeds are judged on the same halves.
_r = random.Random(0)
FEEDBACK, SELECT = set(), set()
for lang in ("en", "hi-en"):
    ids = sorted(c.id for c in DEV if LANG[c.id] == lang)
    _r.shuffle(ids)
    FEEDBACK |= set(ids[: len(ids) // 2])
    SELECT |= set(ids[len(ids) // 2:])
if a.select == "dev":
    FEEDBACK = SELECT = {c.id for c in DEV}

LEDGER = {"extract_calls": 0, "opt_calls": 0, "extract_in": 0, "extract_out": 0,
          "opt_in": 0, "opt_out": 0, "extract_s": 0.0, "opt_s": 0.0}


# ---------------------------------------------------------------- provided helpers
def evaluate(prompt: str, cases, name: str) -> dict:
    """Module 1's run_eval on Module 1's extract_c with `prompt` as the system prompt."""
    X.SYSTEM_PROMPT = prompt
    t0 = time.perf_counter()
    rep = run_eval(name, cases, X.extract_c, make_metric(GRADED_FIELDS),
                   budget_usd=0.5, workers=a.workers, progress=False)
    wall = time.perf_counter() - t0
    X.SYSTEM_PROMPT = PROMPT_0
    b = rep.budget
    LEDGER["extract_calls"] += b["calls"]
    LEDGER["extract_in"] += b["prompt_tokens"]
    LEDGER["extract_out"] += b["completion_tokens"]
    LEDGER["extract_s"] += wall
    rows = {r.id: r for r in rep.results}
    # extract_c never raises: a timeout becomes a blank record with needs_review set,
    # which would be scored as the PROMPT's failure. Those are the machine's failures
    # (a shared GPU), so re-run them, one at a time, and count them.
    infra = [i for i, r in rows.items() if _infra_failure(r)]
    retried = len(infra)
    for _ in range(2):
        if not infra:
            break
        X.SYSTEM_PROMPT = prompt
        again = run_eval(name + "-retry", [c for c in cases if c.id in infra], X.extract_c,
                         make_metric(GRADED_FIELDS), budget_usd=0.5, workers=1, progress=False)
        X.SYSTEM_PROMPT = PROMPT_0
        LEDGER["extract_calls"] += again.budget["calls"]
        rows.update({r.id: r for r in again.results})
        infra = [i for i in infra if _infra_failure(rows[i])]
    wall = time.perf_counter() - t0
    return {"rows": rows, "wall_s": round(wall, 1), "calls": b["calls"], "infra_retried": retried,
            "infra_unresolved": len(infra),
            "in_tokens_per_call": round(b["prompt_tokens"] / max(b["calls"], 1))}


def _infra_failure(r) -> bool:
    reason = str((r.output or {}).get("review_reason", "")) if isinstance(r.output, dict) else ""
    return bool(r.error) or any(k in reason for k in ("Timeout", "APIConnection", "ServiceUnavailable",
                                                       "InternalServer", "RateLimit"))


def score(ev: dict, ids=None) -> dict:
    """Field and record accuracy, en and hi-en separately, per field: over `ids`."""
    rows = [r for i, r in ev["rows"].items() if ids is None or i in ids]

    def agg(rs):
        if not rs:
            return {"n": 0}
        return {"n": len(rs),
                "field": round(statistics.fmean(r.metrics.get("field_accuracy", 0.0) for r in rs), 3),
                "record": round(statistics.fmean(r.metrics.get("record_accuracy", 0.0) for r in rs), 3),
                "needs_review": sum(bool(r.metrics.get("needs_review")) for r in rs),
                "errors": sum(r.error is not None for r in rs)}

    out = {"all": agg(rows), "en": agg([r for r in rows if LANG[r.id] == "en"]),
           "hi-en": agg([r for r in rows if LANG[r.id] == "hi-en"])}
    out["per_field"] = {f: round(statistics.fmean(r.metrics.get(f"field.{f}", 0.0) for r in rows), 3)
                        for f in GRADED_FIELDS} if rows else {}
    return out


def failures(ev: dict, ids) -> list[dict]:
    """Tickets in `ids` where a prompt-controlled field is wrong, with what was wrong."""
    out = []
    for i in sorted(ids):
        r = ev["rows"][i]
        pred = r.output if isinstance(r.output, dict) else {}
        wrong = [(f, pred.get(f), GOLD[i][f]) for f in MODEL_FIELDS
                 if r.metrics.get(f"field.{f}", 1.0) < 1.0]
        if wrong or r.error:
            out.append({"id": i, "language": LANG[i], "ticket": TEXT[i], "wrong": wrong,
                        "error": r.error})
    return out


def paired_bootstrap(ev_a: dict, ev_b: dict, ids, n: int = 2000) -> dict:
    """Per-ticket field-accuracy difference b - a, with a 95% bootstrap interval."""
    ids = sorted(ids)
    d = [ev_b["rows"][i].metrics.get("field_accuracy", 0.0) - ev_a["rows"][i].metrics.get("field_accuracy", 0.0)
         for i in ids]
    rng = random.Random(12345)
    means = sorted(statistics.fmean(rng.choices(d, k=len(d))) for _ in range(n))
    return {"diff": round(statistics.fmean(d), 3),
            "ci95": [round(means[int(0.025 * n)], 3), round(means[int(0.975 * n) - 1], 3)],
            "tickets_better": sum(x > 0 for x in d), "tickets_worse": sum(x < 0 for x in d)}


def propose(meta_prompt: str, rnd: int) -> tuple[str, dict]:
    """One optimiser call. Returns (candidate prompt or "", usage)."""
    t0 = time.perf_counter()
    try:
        r = chat(meta_prompt, model=OPT, temperature=a.opt_temperature, max_tokens=3000,
                 return_full=True, seed=a.seed * 1000 + rnd)
    except Exception as exc:                                    # noqa: BLE001
        # A failed proposal is a lost round, not a crashed experiment.
        LEDGER["opt_calls"] += 1
        LEDGER["opt_s"] += time.perf_counter() - t0
        return "", {"seconds": round(time.perf_counter() - t0, 1), "in": 0, "out": 0,
                    "finish": f"{type(exc).__name__}", "raw_head": str(exc)[:300]}
    s = time.perf_counter() - t0
    u = r["usage"]
    LEDGER["opt_calls"] += 1
    LEDGER["opt_in"] += u["prompt_tokens"]
    LEDGER["opt_out"] += u["completion_tokens"]
    LEDGER["opt_s"] += s
    text = r["text"] or ""
    # The last <prompt> block: the reply may quote the old prompt before the new one.
    # An unclosed final block (the reply hit max_tokens) still counts.
    blocks = [b.strip() for b in re.findall(r"<prompt>(.*?)(?:</prompt>|\Z)", text, re.DOTALL)]
    cand = next((b for b in reversed(blocks) if b), "")
    return cand, {"seconds": round(s, 1), "in": u["prompt_tokens"], "out": u["completion_tokens"],
                  "finish": r.get("finish_reason"), "raw_head": text[:300]}


# ---------------------------------------------------------------- the two decisions
def critique_prompt(current: str, sc: dict, fails: list[dict], rng: random.Random) -> str:
    """The message to the optimiser.  TODO 1 -- write it.

    `current` is the text the optimiser edits, for the best prompt so far: with
    --mode append (the default) the list of additional rules under Module 1's fixed
    prompt ("" at round 0; compose() shows how they are joined to PROMPT_0); with
    --mode rewrite the whole system prompt.  `sc` is score(...) on the feedback tickets
    (sc["per_field"], sc["all"]["n"]); `fails` is failures(...): one dict per ticket
    with "id", "language", "ticket" (the text) and "wrong" = [(field, predicted, gold)].
    RULES (the annotation rules from your Module 1 data/README.md) and MODEL_FIELDS
    are defined above; `a.show` is how many failing tickets to show.

    Decide, and be ready to defend in the report:
      - Does the optimiser see the annotation rules? (What happens to the rules it
        writes if it only sees examples?)
      - How many failing tickets, which ones, and how much of each? All of them every
        round, or a different sample each round (rng.sample)? Mind the context window.
      - What does it need to be told it CANNOT change (the schema; the regex fields)?
      - How do you ask for general rules rather than rules about these tickets? Then
        measure whether asking was enough (dev gain vs test gain).
      - The reply format: propose() takes the LAST block between <prompt> and </prompt>.
    """
    shown = rng.sample(fails, min(a.show, len(fails)))          # a fresh sample each round
    per_field = ", ".join(f"{k} {v:.3f}" for k, v in sorted(sc.get("per_field", {}).items()) if k in MODEL_FIELDS)
    lines = []
    for f in shown:
        wrong = "; ".join(f"{fld}: predicted {p!r}, gold {g!r}" for fld, p, g in f["wrong"])
        lines.append(f"- [{f['language']}] {f['ticket'][:600]}\n  wrong: {wrong}")
    base = PROMPT_0 if a.mode == "append" else ""
    task = ("Write the COMPLETE new list of additional rules (at most 8 short rules, under 150 words), "
            "keeping any current rule that still helps." if a.mode == "append"
            else "Write the COMPLETE new system prompt.")
    return (
        "You improve the system prompt of a support-ticket field extractor.\n\n"
        + (f"THE FIXED BASE PROMPT (you cannot change it):\n{base}\n\n" if base else "")
        + f"CURRENT {'ADDITIONAL RULES' if a.mode == 'append' else 'PROMPT'}:\n{current or '(none yet)'}\n\n"
        f"THE ANNOTATION GUIDELINES (the gold labels follow these; never contradict them):\n{RULES}\n\n"
        f"Accuracy per field on {sc['all']['n']} tickets: {per_field}\n\n"
        f"Some tickets the extractor got wrong (only the wrong fields shown):\n" + "\n".join(lines) + "\n\n"
        "You may only influence these fields: category, urgency, sentiment, product, language. "
        "escalate is computed from urgency; policy_number and contains_pii are extracted by code, "
        "and the output schema is fixed: write no rules about them.\n"
        "Write GENERAL rules that follow from the annotation guidelines and would fix a whole class of "
        "errors on unseen tickets. Never mention a specific ticket, customer, number or ID.\n\n"
        f"First give a short diagnosis (3 sentences at most). Then: {task} "
        "Put it between <prompt> and </prompt>.")


def accept(cand: dict, best: dict) -> bool:
    """The acceptance rule.  TODO 2 -- write it.

    `cand` and `best` are score(...) on the SELECTION tickets (all of dev with
    --select dev; the other half with --select split): ["all"]["field"],
    ["all"]["record"], ["hi-en"]["field"], ["per_field"][...].

    Decide: which number decides? Is a tie an improvement? Should a candidate that
    gains field accuracy but loses records, or loses Hinglish, be kept? Do you want a
    margin, and how big is one ticket's worth of field accuracy on these tickets?
    """
    # Field accuracy decides, by more than one field on one ticket (1/(8*n), a noise margin),
    # and it may not buy that with records or Hinglish: no loss there beyond the same margin.
    n = max(cand["all"].get("n", 1), 1)
    margin = 1 / (8 * n)
    if cand["all"]["field"] < best["all"]["field"] + margin:
        return False
    if cand["all"]["record"] < best["all"]["record"] - 1 / n:
        return False
    hc, hb = cand.get("hi-en", {}).get("field"), best.get("hi-en", {}).get("field")
    return hc is None or hb is None or hc >= hb - 0.02


# ---------------------------------------------------------------- the loop
def main() -> None:
    print(f"extractor {a.model} {OPTIONS[a.model]}   optimiser {OPT} {OPTIONS[OPT]}  "
          f"select={a.select}  seed={a.seed}  rounds={a.rounds}", flush=True)
    t_start = time.perf_counter()
    rng = random.Random(a.seed)
    for probe in (lambda: critique_prompt("", {"all": {"n": 0}, "per_field": {}}, [], random.Random(0)),
                  lambda: accept({"all": {"field": 0.0, "record": 0.0}}, {"all": {"field": 0.0, "record": 0.0}})):
        try:                                   # fail before the first model call, not after round 0
            probe()
        except NotImplementedError as exc:
            sys.exit(f"{exc} -- write it first (CODE_GUIDE).")
        except Exception:                      # noqa: BLE001 -- dummy inputs; only the TODO matters here
            pass

    start = "" if a.mode == "append" else PROMPT_0          # the text the optimiser edits
    ev = ev0 = evaluate(compose(start), DEV, "round0-dev")
    best = {"round": 0, "prompt": start, "ev": ev}
    log = [{"round": 0, "accepted": True, "words": len(compose(start).split()),
            "dev": score(ev), "select": score(ev, SELECT), "feedback": score(ev, FEEDBACK),
            "wall_s": ev["wall_s"], "in_tokens_per_call": ev["in_tokens_per_call"],
            "infra": [ev["infra_retried"], ev["infra_unresolved"]], "prompt": PROMPT_0}]
    print(f"round 0  dev field {log[0]['dev']['all']['field']:.3f} record {log[0]['dev']['all']['record']:.3f}"
          f"  select {log[0]['select']['all']['field']:.3f}  ({ev['wall_s']} s)", flush=True)

    for rnd in range(1, a.rounds + 1):
        fb = score(best["ev"], FEEDBACK)
        meta = critique_prompt(best["prompt"], fb, failures(best["ev"], FEEDBACK), rng)
        cand, use = propose(meta, rnd)
        entry = {"round": rnd, "optimiser": use, "meta_prompt_words": len(meta.split())}
        if not cand:
            entry.update(accepted=False, note="no <prompt> in the optimiser's reply")
            log.append(entry)
            print(f"round {rnd}  no candidate ({use['seconds']} s, finish={use['finish']})", flush=True)
            continue
        cev = evaluate(compose(cand), DEV, f"round{rnd}-dev")
        s_c, s_b = score(cev, SELECT), score(best["ev"], SELECT)
        ok = accept(s_c, s_b)
        entry.update(accepted=ok, words=len(compose(cand).split()), edit_words=len(cand.split()), dev=score(cev), select=s_c,
                     feedback=score(cev, FEEDBACK), wall_s=cev["wall_s"],
                     in_tokens_per_call=cev["in_tokens_per_call"],
                     infra=[cev["infra_retried"], cev["infra_unresolved"]], prompt=cand)
        log.append(entry)
        print(f"round {rnd}  dev field {entry['dev']['all']['field']:.3f} record {entry['dev']['all']['record']:.3f}"
              f"  select {s_c['all']['field']:.3f} vs best {s_b['all']['field']:.3f}  "
              f"{'ACCEPT' if ok else 'reject'}  ({len(compose(cand).split())} words; opt {use['seconds']} s, "
              f"eval {cev['wall_s']} s)", flush=True)
        if ok:
            best = {"round": rnd, "prompt": cand, "ev": cev}
        if a.save:                                  # partial results survive a crash
            Path(a.save).parent.mkdir(parents=True, exist_ok=True)
            Path(a.save + ".partial").write_text(json.dumps(
                {"args": vars(a), "best_round": best["round"], "rounds": log}, indent=1, default=str))

    loop_s = time.perf_counter() - t_start
    out = {"args": vars(a), "options": OPTIONS, "best_round": best["round"], "rounds": log,
           "dev_split": {"feedback": sorted(FEEDBACK), "select": sorted(SELECT)},
           "dev_round0_vs_best": paired_bootstrap(ev0, best["ev"], [c.id for c in DEV]),
           "loop_minutes": round(loop_s / 60, 1)}

    if not a.no_test and best["round"] > 0:
        t1 = time.perf_counter()
        t0ev = evaluate(PROMPT_0, TEST, "round0-test")
        tbev = evaluate(compose(best["prompt"]), TEST, "best-test")
        out["test"] = {"round0": score(t0ev), "best": score(tbev),
                       "best_minus_round0": paired_bootstrap(t0ev, tbev, [c.id for c in TEST]),
                       "hi_en_best_minus_round0": paired_bootstrap(
                           t0ev, tbev, [c.id for c in TEST if LANG[c.id] == "hi-en"]),
                       "infra": [t0ev["infra_retried"], t0ev["infra_unresolved"], tbev["infra_retried"], tbev["infra_unresolved"]],
                       "minutes": round((time.perf_counter() - t1) / 60, 1)}
    elif best["round"] == 0:
        out["test"] = "skipped: no candidate beat round 0 on the selection tickets"

    out["ledger"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in LEDGER.items()}
    out["total_minutes"] = round((time.perf_counter() - t_start) / 60, 1)

    d0, db = log[0]["dev"]["all"], next(e for e in log if e["round"] == best["round"])["dev"]["all"]
    print(f"\nbest round {best['round']}:  dev field {d0['field']:.3f} -> {db['field']:.3f}  "
          f"record {d0['record']:.3f} -> {db['record']:.3f}")
    if isinstance(out.get("test"), dict):
        t = out["test"]
        print(f"test:  field {t['round0']['all']['field']:.3f} -> {t['best']['all']['field']:.3f}  "
              f"record {t['round0']['all']['record']:.3f} -> {t['best']['all']['record']:.3f}  "
              f"hi-en field {t['round0']['hi-en']['field']:.3f} -> {t['best']['hi-en']['field']:.3f}  "
              f"diff {t['best_minus_round0']['diff']:+.3f} CI {t['best_minus_round0']['ci95']}")
    print(f"calls: extractor {LEDGER['extract_calls']}, optimiser {LEDGER['opt_calls']};  "
          f"tokens in/out: extractor {LEDGER['extract_in']}/{LEDGER['extract_out']}, "
          f"optimiser {LEDGER['opt_in']}/{LEDGER['opt_out']};  {out['total_minutes']} min")
    if a.save:
        Path(a.save).parent.mkdir(parents=True, exist_ok=True)
        Path(a.save).write_text(json.dumps(out, indent=1, default=str))
        print(f"saved -> {a.save}")


if __name__ == "__main__":
    main()
