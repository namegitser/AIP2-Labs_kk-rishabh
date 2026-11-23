#!/usr/bin/env python3
"""Lab 14 -- your Module 1 Lab 1 harness, pointed at any model.  PROVIDED.

Run it with YOUR MODULE 1 environment, from your Module 1 repo, exactly as you
ran Module 1 (not in the AiP-2 course container, which does not have litellm):

    cd ~/path/to/your-module1-repo
    .venv/bin/python ~/path/to/aip2-team-repo/labs/lab14/harness.py --model ollama/qwen3.5:4b
    .venv/bin/python .../harness.py --model lm_studio/google/gemma-4-e4b        # LM Studio
    .venv/bin/python .../harness.py --profile gemini                             # the API baseline

Nothing in Module 1 changes. This script imports your `aip` toolkit and your
Lab 1 extractor, registers one extra profile that points every tier at the model
under test (Module 1's config.py invites exactly that), and runs your Lab 1
metric on the test split. It adds one thing Module 1 never reported: the scores
for English and Hinglish tickets SEPARATELY.

    --extractor labs.lab1.extract      your own Lab 1 (default)
    --extractor solutions.lab1_extract the Module 1 reference, if yours is unfinished

LM Studio: start its server (Developer tab, or `lms server start`), load the
model, and set LM_STUDIO_API_BASE if it is not http://localhost:1234/v1.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--module1", default=".", help="your Module 1 repo (default: the current folder)")
ap.add_argument("--model", help="ollama/<name>, lm_studio/<name>, or any litellm model string")
ap.add_argument("--profile", help="an existing Module 1 profile instead, e.g. gemini")
ap.add_argument("--split", default="test", choices=["dev", "test"])
ap.add_argument("--extractor", default="labs.lab1.extract")
ap.add_argument("--workers", type=int, default=1, help="1 = honest per-ticket latency")
ap.add_argument("--n", type=int, default=0, help="first N tickets only (a slow laptop)")
ap.add_argument("--save", default="")
ap.add_argument("--no-think", action="store_true", help="ask the runtime not to reason first (think=False)")
ap.add_argument("--ctx", type=int, default=0, help="Ollama context window (num_ctx); 0 = the runtime's default")
a = ap.parse_args()
# Module 1's response cache is keyed on model, messages and temperature -- NOT on
# the options below. With the cache on, a --no-think run would silently return a
# thinking run's answers (and every timing would be a cache hit). So it is off.
os.environ["AIP_CACHE"] = "0"
if not (a.model or a.profile):
    ap.error("give --model or --profile")

M1 = Path(a.module1).resolve()
if not (M1 / "aip" / "config.py").exists():
    sys.exit(f"{M1} is not a Module 1 repo (no aip/config.py). Run from it, or pass --module1.")
sys.path.insert(0, str(M1))
os.environ.setdefault("LM_STUDIO_API_BASE", "http://localhost:1234/v1")
import aip.config as C  # noqa: E402

if a.model:
    # Every tier -> the model under test. Embeddings are not used by Lab 1.
    C.PROFILES["lab14"] = {"SMALL": a.model, "MAIN": a.model, "LARGE": a.model,
                           "EMBED": C.PROFILES["ollama"]["EMBED"]}
    C.settings.profile = "lab14"
else:
    C.settings.profile = a.profile
if a.model and a.model.split("/")[0] in ("ollama", "lm_studio"):
    C.FREE_PREFIXES = tuple({*C.FREE_PREFIXES, "lm_studio/"})   # your hardware: genuinely free

import litellm  # noqa: E402

_extra = {}
if a.no_think:
    # The same request, spelled per runtime (measured): Ollama honours think=False;
    # LM Studio ignores it and honours reasoning_effort -- which litellm refuses to
    # send to lm_studio/ models, so it goes in the raw request body.
    if (a.model or "").startswith("ollama/"):
        _extra["think"] = False
    else:
        _extra["extra_body"] = {"reasoning_effort": "none"}
if a.ctx:
    _extra["num_ctx"] = a.ctx
if _extra:
    _completion = litellm.completion

    def _with_options(*args, **kw):
        # aip.llm imports litellm.completion at call time, so this reaches every call.
        return _completion(*args, **{**_extra, **kw})

    litellm.completion = _with_options

import importlib  # noqa: E402

from aip.evals import load_cases, run_eval  # noqa: E402
from labs.lab1.run_eval import GRADED_FIELDS, make_metric  # noqa: E402

extract_c = importlib.import_module(a.extractor).extract_c
cases = load_cases(M1 / f"data/eval/extraction_{a.split}.jsonl")
if a.n:
    cases = cases[: a.n]
lang = {c.id: c.expected["language"] for c in cases}
print(f"{len(cases)} tickets ({sum(v == 'hi-en' for v in lang.values())} Hinglish) -> "
      f"{C.settings.models['SMALL']}", flush=True)

t0 = time.perf_counter()
rep = run_eval(f"lab14-{C.settings.models['SMALL']}-{a.split}", cases, extract_c,
               make_metric(GRADED_FIELDS), budget_usd=0.5, workers=a.workers)
wall = time.perf_counter() - t0


def agg(results) -> dict:
    if not results:                     # e.g. --n 1 draws no Hinglish ticket
        return {"n": 0}
    return {"n": len(results),
            "errors": sum(r.error is not None for r in results),
            "needs_review": sum(bool(r.metrics.get("needs_review")) for r in results),
            "field_accuracy": round(statistics.fmean(r.metrics.get("field_accuracy", 0.0) for r in results), 3),
            "record_accuracy": round(statistics.fmean(r.metrics.get("record_accuracy", 0.0) for r in results), 3),
            "schema_valid": round(statistics.fmean(r.metrics.get("schema_valid", 0.0) for r in results), 3)}


lat = sorted(r.latency_ms for r in rep.results)
out = {"options": _extra, "model": C.settings.models["SMALL"], "split": a.split, "extractor": a.extractor,
       "all": agg(rep.results),
       "en": agg([r for r in rep.results if lang[r.id] == "en"]),
       "hi-en": agg([r for r in rep.results if lang[r.id] == "hi-en"]),
       "per_field": {k.removeprefix("field."): round(v, 3) for k, v in rep.aggregate().items()
                     if k.startswith("field.")},
       "p50_ms": round(lat[len(lat) // 2]), "p95_ms": round(lat[max(int(len(lat) * 0.95) - 1, 0)]),
       "wall_s": round(wall, 1), "workers": a.workers}
print(json.dumps(out, indent=1))
if a.save:
    Path(a.save).parent.mkdir(parents=True, exist_ok=True)
    Path(a.save).write_text(json.dumps(out, indent=1))
    print(f"saved -> {a.save}")
