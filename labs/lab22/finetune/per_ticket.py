#!/usr/bin/env python3
"""Run the UNCHANGED Lab 14 harness and also keep its per-ticket results.  PROVIDED.

harness.py prints and saves aggregates only. This wrapper executes harness.py
itself (runpy, same arguments), after wrapping aip.evals.run_eval so that the
EvalReport it returns is also written ticket by ticket. Nothing the harness
computes changes; its own --save output is byte-for-byte what it would be.

    cd <Module 1 repo>
    PER_TICKET_OUT=out_tickets.json .venv/bin/python per_ticket.py \
        <AIP2>/labs/lab14/harness.py --model ollama/aip2-lab22-ft --ctx 8192 \
        --extractor solutions.lab1_extract --save out.json
"""
import json
import os
import runpy
import sys
from pathlib import Path

os.environ["AIP_CACHE"] = "0"          # as harness.py sets it, before aip.config is imported
sys.path.insert(0, str(Path.cwd()))
import aip.evals as E  # noqa: E402

_real = E.run_eval


def run_eval(*args, **kw):
    rep = _real(*args, **kw)
    rows = []
    for r in rep.results:
        out = r.output.model_dump() if hasattr(r.output, "model_dump") else r.output
        rows.append({"id": r.id, "output": out, "metrics": r.metrics, "error": r.error,
                     "latency_ms": round(r.latency_ms, 1)})
    Path(os.environ["PER_TICKET_OUT"]).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return rep


E.run_eval = run_eval
harness = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(harness, run_name="__main__")
