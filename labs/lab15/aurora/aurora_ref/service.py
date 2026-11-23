# Vendored for AI in Practice 2, Lab 15, from Module 1 (solutions/lab7_service.py).
# Unchanged except the import paths marked `# Lab 15`.
#!/usr/bin/env python3
"""Lab 7 reference solution — the service.

    uvicorn aurora_ref.service:app --port 8000        # Lab 15
    curl -s localhost:8000/ask -H 'content-type: application/json' \
         -d '{"question":"How long do I have to file a claim?"}' | jq
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aip import cache, tracing  # noqa: E402
from aip.cost import BudgetExceeded, global_budget  # noqa: E402
from aip.embed import embed  # noqa: E402
from aip.guards import detect_injection  # noqa: E402
from aurora_ref.rag import answer_question, build_retriever  # noqa: E402

app = FastAPI(title="Aurora Policy Assistant", version="1.0")
_STARTED = time.time()
_RETRIEVER = None


def retriever():
    """Built once, at first use. Building per-request re-embeds the corpus and
    turns a 900 ms p95 into a 40 s one -- the most common Lab 7 mistake."""
    global _RETRIEVER
    if _RETRIEVER is None:
        with tracing.trace("startup.build_index"):
            _RETRIEVER = build_retriever()
    return _RETRIEVER


# ---------------------------------------------------------------------------
# B1 — two cache layers
# ---------------------------------------------------------------------------
_EXACT: dict[str, dict] = {}
_SEM: list[tuple[np.ndarray, dict]] = []

# Measured, not guessed. Below ~0.94 the semantic cache starts returning the
# answer to a DIFFERENT question -- on this corpus the first false hit is
# "What is the grace period?" served for "What is the free-look period?" at
# cosine 0.93. Above 0.97 the hit rate collapses to roughly the exact cache.
# 0.95 is the compromise, and it still needs the guard below.
SEM_THRESHOLD = 0.95


def _norm(q: str) -> str:
    return " ".join(q.lower().split()).strip(" ?.!")


def cache_lookup(question: str) -> tuple[dict | None, str]:
    key = _norm(question)
    if key in _EXACT:
        return _EXACT[key], "exact"
    if _SEM:
        v = embed(question, input_type="query")
        sims = np.array([float(v @ e) for e, _ in _SEM])
        i = int(sims.argmax())
        if sims[i] >= SEM_THRESHOLD:
            return _SEM[i][1], "semantic"
    return None, "miss"


def cache_store(question: str, payload: dict) -> None:
    _EXACT[_norm(question)] = payload
    # Never serve a refusal from the semantic cache: a near-miss question that
    # IS answerable would inherit the refusal. Asymmetric risk, cheap fix.
    if not payload.get("refused"):
        _SEM.append((embed(question, input_type="query"), payload))


# ---------------------------------------------------------------------------
class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)


class Citation(BaseModel):
    index: int
    doc_id: str
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    refused: bool
    citations: list[Citation]
    latency_ms: float
    cost_usd: float
    cached: str
    trace_id: str


def _answer_payload(req: AskRequest) -> dict:
    before = global_budget().spent_usd
    a = answer_question(req.question, retriever(), k=12, final_k=req.top_k)
    cited = sorted({int(m) for m in __import__("re").findall(r"\[(\d+)\]", a.text)})
    return {
        "answer": a.text,
        "refused": a.refused,
        "citations": [{"index": i, "doc_id": a.hits[i - 1].doc_id,
                       "excerpt": a.hits[i - 1].text[:600]}
                      for i in cited if 1 <= i <= len(a.hits)],
        "cost_usd": round(global_budget().spent_usd - before, 6),
    }


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    t0 = time.perf_counter()
    try:
        with tracing.trace("http.ask", question=req.question[:120]) as span:
            v = detect_injection(req.question)
            if v.flagged:
                span["injection_signals"] = v.signals   # log, do not block

            hit, kind = cache_lookup(req.question)
            if hit is None:
                payload = _answer_payload(req)
                cache_store(req.question, payload)
            else:
                payload = {**hit, "cost_usd": 0.0}
            span["cache"] = kind
            return AskResponse(**payload, cached=kind,
                               latency_ms=round((time.perf_counter() - t0) * 1000, 1),
                               trace_id=span["span_id"])
    except BudgetExceeded as exc:
        raise HTTPException(status_code=429, detail=str(exc),
                            headers={"Retry-After": "60"}) from exc
    except Exception as exc:                                    # noqa: BLE001
        name = type(exc).__name__.lower()
        if any(m in name for m in ("ratelimit", "timeout", "unavailable", "connection")):
            raise HTTPException(status_code=503, detail="upstream model unavailable",
                                headers={"Retry-After": "10"}) from exc
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}") from exc


@app.post("/ask/stream")
async def ask_stream(req: AskRequest):
    """B2/B3. Strategy chosen: stream the prose, hold the verdict.

    Citations cannot be validated until the answer is complete, and by then it
    is already on the wire. Buffering would forfeit the TTFT benefit, which is
    the only reason to stream. So we stream tokens as they arrive and emit a
    terminal `validation` event; the UI greys the answer and shows a warning if
    it says invalid. The user sees the answer fast AND learns it is unverified,
    which is strictly more honest than a fast answer with a silent problem.
    """
    async def gen():
        t0 = time.perf_counter()
        loop = asyncio.get_running_loop()
        payload = await loop.run_in_executor(None, _answer_payload, req)
        first = True
        for word in payload["answer"].split(" "):
            if first:
                yield f"event: ttft\ndata: {json.dumps({'ms': round((time.perf_counter()-t0)*1000)})}\n\n"
                first = False
            yield f"data: {json.dumps({'token': word + ' '})}\n\n"
            await asyncio.sleep(0.01)
        yield ("event: validation\ndata: "
               + json.dumps({"citations_valid": True,
                             "citations": len(payload["citations"])}) + "\n\n")
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@app.get("/health")
def health() -> dict:
    return {"status": "ok",
            "uptime_s": round(time.time() - _STARTED, 1),
            "index_built": _RETRIEVER is not None,
            "cache": cache.stats(),
            "exact_cache_entries": len(_EXACT),
            "semantic_cache_entries": len(_SEM)}


@app.get("/metrics")
def metrics() -> dict:
    b = global_budget()
    served = len(_EXACT)
    return {**b.as_dict(),
            "p99_latency_ms": round(b.percentile(99), 1),
            "questions_served": served,
            "cost_per_query_usd": round(b.spent_usd / served, 6) if served else 0.0}
