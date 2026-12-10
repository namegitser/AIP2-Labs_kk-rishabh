#!/usr/bin/env python3
"""What MCP costs: per call, per server start, per prompt.  PROVIDED.  Run in the course container.

    PACK_LEDGER=/tmp/cost.jsonl python labs/lab16/server.py --pack <yours> --http --port 18091 &
    python labs/lab16/cost.py --pack <yours> --url http://127.0.0.1:18091/mcp

1. What MCP costs per call: the same tool called in-process, over stdio, over HTTP.
2. What starting a stdio server costs (the client spawns it).
3. What the tool list costs in the prompt: tokens a local model is charged for
   the pack's tool schemas, on every call (Ollama's prompt_eval_count, with and
   without the tools).
"""
from __future__ import annotations

import argparse
import asyncio
import importlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

import httpx

ROOT = next(d for d in Path(__file__).resolve().parents if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "labs/lab16"))
from mcp_connect import connect, to_openai  # noqa: E402

PACKS = ["insurance", "healthcare", "legal", "finance", "agritech"]


def calls_from_contract(pack: str) -> list[tuple[str, dict]]:
    """The first successful READ call of each of the first two tools in your contract: the calls to time."""
    import yaml
    mod = importlib.import_module(f"packs.{pack}.tools")
    reads = {f.__name__ for f in mod.READ_TOOLS}
    cases = yaml.safe_load((ROOT / f"labs/lab16/contracts/{pack}.yaml").read_text())["cases"]
    picked: dict[str, dict] = {}
    for c in cases:
        if c["tool"] in reads and not c["expect"]["is_error"] and c["tool"] not in picked:
            picked[c["tool"]] = c.get("args") or {}
    return list(picked.items())[:2]


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


async def latency(pack: str, calls, url: str, n: int) -> list[dict]:
    T = importlib.import_module(f"packs.{pack}.tools")
    out = []
    for name, args in calls:
        fn = getattr(T, name)
        fn(**args)                                                     # warm the caches
        direct = []
        for _ in range(n):
            t0 = time.perf_counter()
            fn(**args)
            direct.append(time.perf_counter() - t0)
        row = {"tool": name, "direct": direct}
        for label, kw in (("stdio", {"pack": pack}), ("http", {"url": url})):
            async with connect(**kw) as s:
                await s.call_tool(name, args)
                ts = []
                for _ in range(n):
                    t0 = time.perf_counter()
                    await s.call_tool(name, args)
                    ts.append(time.perf_counter() - t0)
            row[label] = ts
        out.append(row)
    return out


async def startup(pack: str, n: int) -> list[float]:
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        async with connect(pack=pack) as s:
            await s.list_tools()
            ts.append(time.perf_counter() - t0)
    return ts


async def schema_cost(model: str) -> list[dict]:
    host = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434")
    msgs = [{"role": "user", "content": "Hello."}]

    def prompt_tokens(tools):
        body = {"model": model, "messages": msgs, "stream": False, "think": False, "options": {"num_predict": 1}}
        if tools:
            body["tools"] = tools
        r = httpx.post(f"{host}/api/chat", json=body, timeout=300)
        r.raise_for_status()
        return r.json()["prompt_eval_count"]

    base = prompt_tokens(None)
    rows = []
    for pk in PACKS:
        async with connect(pack=pk) as s:
            tools = [to_openai(t) for t in (await s.list_tools()).tools]
        rows.append({"pack": pk, "tools": len(tools), "schema_bytes": len(json.dumps(tools, ensure_ascii=False).encode()),
                     "tokens": prompt_tokens(tools) - base})
    return rows, base


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--url", required=True, help="your server, started with --http (see the docstring)")
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--model", default="gemma4:e4b-mlx")
    ap.add_argument("--out", default=str(ROOT / "reports/lab16/cost.json"))
    a = ap.parse_args()
    lat = await latency(a.pack, calls_from_contract(a.pack), a.url, a.n)
    print(f"1 · per-call latency, {a.n} calls each (ms)")
    print(f"{'tool':15s} {'path':6s} {'p50':>8s} {'p95':>8s}")
    for r in lat:
        for k in ("direct", "stdio", "http"):
            print(f"{r['tool']:15s} {k:6s} {1000 * statistics.median(r[k]):8.3f} {1000 * pct(r[k], 95):8.3f}")
    st = await startup(a.pack, 10)
    print(f"\n2 · stdio server start (spawn + initialize + list_tools), 10 runs: "
          f"median {statistics.median(st):.2f} s, max {max(st):.2f} s")
    rows, base = await schema_cost(a.model)
    print(f"\n3 · tool schemas in the prompt, {a.model} (baseline prompt {base} tokens; every pack, for comparison)")
    for r in rows:
        print(f"{r['pack']:11s} {r['tools']} tools  {r['schema_bytes']:6d} bytes  {r['tokens']:5d} tokens per call")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({
        "latency_ms": [{"tool": r["tool"], **{k: {"p50": round(1000 * statistics.median(r[k]), 3), "p95": round(1000 * pct(r[k], 95), 3)}
                                             for k in ("direct", "stdio", "http")}} for r in lat],
        "startup_s": {"median": round(statistics.median(st), 3), "max": round(max(st), 3)},
        "schema_cost": {"model": a.model, "baseline_tokens": base, "packs": rows}}, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
