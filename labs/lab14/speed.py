#!/usr/bin/env python3
"""Lab 14 -- how fast, and how big, is a local model on THIS laptop?  PROVIDED.

    python labs/lab14/speed.py qwen3.5:4b                    # Ollama (default)
    python labs/lab14/speed.py qwen3.5:4b --runs 5 --ctx 4096
    python labs/lab14/speed.py google/gemma-4-e4b --lmstudio  # LM Studio's OpenAI endpoint

Standard library only: runs in the course container (the runtimes are reached
at host.docker.internal) or natively with any Python 3.10+. The runtimes always
run natively on your laptop: a model inside Docker on a Mac cannot reach the
GPU (measured 10x slower).

What it measures, per run, with the same prompt (a real Aurora ticket and the
Lab 1 instruction), after one warm-up run that is reported separately:

    load       seconds to get the weights into memory (the warm-up only)
    TTFT       time to first token: queueing + prefill
    prefill    prompt tokens per second (reading the input)
    decode     output tokens per second (writing the answer) -- what "tok/s" usually means
    resident   memory the runtime reports for the loaded model (Ollama only)

and the hardware arithmetic from T8, to compare with `resident`:

    weights  ~= parameters x bits-per-weight / 8
    KV cache ~= 2 x layers x kv_heads x head_dim x context x 2 bytes (fp16)
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import time
import urllib.request

# Inside the course container the runtimes are on the host; natively, on localhost.
# The course container sets OLLAMA_HOST (compose.yaml); so does a native Ollama install.
_HOST = "host.docker.internal" if os.environ.get("AIP2_IN_CONTAINER") else "localhost"
OLLAMA = os.environ.get("OLLAMA_HOST", f"http://{_HOST}:11434").rstrip("/")
if not OLLAMA.startswith("http"):
    OLLAMA = "http://" + OLLAMA
LMSTUDIO = os.environ.get("LMSTUDIO_HOST", f"http://{_HOST}:1234").rstrip("/")
# Effective bits per weight, including block scales (llama.cpp's own figures).
BITS = {"Q4_0": 4.5, "Q4_K_M": 4.85, "Q5_K_M": 5.7, "Q6_K": 6.6, "Q8_0": 8.5, "F16": 16.0, "BF16": 16.0}

PROMPT = """Extract the fields of this support ticket as JSON with keys category, urgency (1-4),
sentiment, policy_number, product, escalate, contains_pii, language.

Ticket:
Namaste, mera claim abhi tak pending hai for 3 weeks now. Policy AUR-2167410, gold plan.
Hospital ne cashless deny kar diya aur ab reimbursement bhi nahi ho raha. Please escalate,
this is very frustrating. Contact me at 9851952415."""


def post(url: str, body: dict, timeout: float = 600) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def get(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read())


def ollama_run(model: str, ctx: int, max_tokens: int) -> dict:
    t0 = time.perf_counter()
    # A unique first line defeats the runtime's prompt cache: otherwise every run after
    # the first reuses the cached prompt and "prefill" reads thousands of tokens/s.
    prompt = f"Request {time.time_ns()}.\n{PROMPT}"
    r = post(f"{OLLAMA}/api/generate", {"model": model, "prompt": prompt, "stream": False, "think": False,
                                        "options": {"temperature": 0, "num_ctx": ctx, "num_predict": max_tokens}})
    wall = time.perf_counter() - t0
    ns = 1e9
    return {"load_s": r.get("load_duration", 0) / ns,
            "ttft_s": (r.get("load_duration", 0) + r.get("prompt_eval_duration", 0)) / ns,
            "prefill_tps": r.get("prompt_eval_count", 0) / max(r.get("prompt_eval_duration", 1) / ns, 1e-9),
            "decode_tps": r.get("eval_count", 0) / max(r.get("eval_duration", 1) / ns, 1e-9),
            "out_tokens": r.get("eval_count", 0), "wall_s": wall}


def lmstudio_run(model: str, ctx: int, max_tokens: int) -> dict:
    """OpenAI-compatible streaming: TTFT from the first content chunk, decode rate after it."""
    body = {"model": model, "messages": [{"role": "user", "content": f"Request {time.time_ns()}.\n{PROMPT}"}],
            "temperature": 0,
            "max_tokens": max_tokens, "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(f"{LMSTUDIO}/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    first = None
    usage = {}
    with urllib.request.urlopen(req, timeout=600) as r:
        for line in r:
            line = line.decode().strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            chunk = json.loads(line[5:])
            if chunk.get("usage"):
                usage = chunk["usage"]
            delta = (chunk.get("choices") or [{}])[0].get("delta", {})
            if first is None and (delta.get("content") or delta.get("reasoning_content")):
                first = time.perf_counter()
    end = time.perf_counter()
    out = usage.get("completion_tokens", 0)
    return {"load_s": 0.0, "ttft_s": (first or end) - t0,
            "prefill_tps": usage.get("prompt_tokens", 0) / max((first or end) - t0, 1e-9),
            "decode_tps": max(out - 1, 0) / max(end - (first or end), 1e-9),
            "out_tokens": out, "wall_s": end - t0}


def arithmetic(model: str, ctx: int) -> dict:
    """T8's estimate from the model's own metadata (Ollama only)."""
    info = post(f"{OLLAMA}/api/show", {"model": model})
    mi, det = info.get("model_info", {}), info.get("details", {})
    arch = mi.get("general.architecture", "")
    params = mi.get("general.parameter_count") or 0
    layers = mi.get(f"{arch}.block_count") or 0
    kv_heads = mi.get(f"{arch}.attention.head_count_kv") or mi.get(f"{arch}.attention.head_count") or 0
    if isinstance(kv_heads, list):                       # per-layer lists in some architectures
        kv_heads = max(kv_heads)
    head_dim = mi.get(f"{arch}.attention.key_length") or (
        (mi.get(f"{arch}.embedding_length") or 0) // max(mi.get(f"{arch}.attention.head_count") or 1, 1))
    q = det.get("quantization_level", "")
    bits = BITS.get(q.upper())
    weights = params * bits / 8 / 1e9 if bits and params else None
    kv = 2 * layers * kv_heads * head_dim * ctx * 2 / 1e9 if layers and kv_heads and head_dim else None
    return {"params_b": round(params / 1e9, 2) if params else None, "quant": q,
            "weights_gb_est": round(weights, 2) if weights else None,
            "kv_gb_est": round(kv, 2) if kv is not None else None,
            "note": "" if weights else f"no bits-per-weight table entry for {q!r}: estimate by hand"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--lmstudio", action="store_true")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--max-tokens", type=int, default=200)
    a = ap.parse_args()
    run = lmstudio_run if a.lmstudio else ollama_run
    if not a.lmstudio:
        get(f"{OLLAMA}/api/tags")                       # fail fast if Ollama is not running
    warm = run(a.model, a.ctx, a.max_tokens)            # includes loading the weights
    runs = [run(a.model, a.ctx, a.max_tokens) for _ in range(a.runs)]
    med = {k: round(statistics.median(r[k] for r in runs), 2) for k in ("ttft_s", "prefill_tps", "decode_tps", "wall_s")}
    out = {"model": a.model, "runtime": "lmstudio" if a.lmstudio else "ollama", "ctx": a.ctx,
           "load_s_first": round(warm["load_s"], 2), "cold_wall_s": round(warm["wall_s"], 2),
           **med, "out_tokens": runs[-1]["out_tokens"], "runs": a.runs}
    if not a.lmstudio:
        ps = [m for m in get(f"{OLLAMA}/api/ps").get("models", []) if m["name"] == a.model or m["model"] == a.model or m["name"].startswith(f"{a.model}:")]
        if ps:
            out["resident_gb"] = round(ps[0]["size"] / 1e9, 2)
            out["on_gpu_gb"] = round(ps[0].get("size_vram", 0) / 1e9, 2)
        out["estimate"] = arithmetic(a.model, a.ctx)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
