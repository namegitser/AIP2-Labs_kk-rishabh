#!/usr/bin/env python3
"""A second, independent MCP client: the OpenAI Agents SDK's.  PROVIDED.

    python labs/lab16/second_client.py --pack finance                 # stdio
    python labs/lab16/second_client.py --pack finance --url http://127.0.0.1:18090/mcp

It lists the server's tools and runs every case in your contract file through the
SDK's MCP client (agents.mcp), then runs the same cases through your client's
connection (mcp_connect) and compares the two, call by call. "The same server works
from two clients, unchanged" is this script printing IDENTICAL for every case.

No model is called here. Lab 17 hands this same MCPServerStdio object to an Agent.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

import yaml
from agents.exceptions import UserError
from agents.mcp import MCPServerStdio, MCPServerStreamableHttp

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp_connect import ROOT, connect, stdio_params  # noqa: E402


def _text(res) -> str:
    return " ".join(getattr(c, "text", "") for c in res.content)


def sdk_server(pack: str, url: str | None, ledger: str):
    if url:
        return MCPServerStreamableHttp(params={"url": url}, name=f"sdk-{pack}")
    p = stdio_params(pack, ledger)
    return MCPServerStdio(params={"command": p.command, "args": p.args, "env": p.env, "cwd": p.cwd},
                          name=f"sdk-{pack}", client_session_timeout_seconds=30)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--url")
    ap.add_argument("--contract")
    a = ap.parse_args()
    contract = Path(a.contract) if a.contract else ROOT / f"labs/lab16/contracts/{a.pack}.yaml"
    cases = yaml.safe_load(contract.read_text())["cases"]
    ledger = str(Path(tempfile.gettempdir()) / f"second_client_{a.pack}.jsonl")

    async with sdk_server(a.pack, a.url, ledger) as srv:
        sdk_tools = {t.name: t for t in await srv.list_tools()}
        sdk_out = []
        for c in cases:
            try:
                res = await srv.call_tool(c["tool"], c.get("args") or {})
                sdk_out.append((bool(res.is_error), _text(res)))
            except UserError as e:                    # the SDK refused before the server saw the call
                sdk_out.append((True, f"[client-side] {e}"))
    async with connect(pack=None if a.url else a.pack, url=a.url, ledger=ledger) as s:
        own_tools = {t.name: t for t in (await s.list_tools()).tools}
        own_out = []
        for c in cases:
            res = await s.call_tool(c["tool"], c.get("args") or {})
            own_out.append((bool(res.is_error), _text(res)))

    def schema(t):
        return json.dumps(getattr(t, "input_schema", None) or getattr(t, "inputSchema", None), sort_keys=True)

    same_tools = sorted(sdk_tools) == sorted(own_tools) and all(
        schema(sdk_tools[n]) == schema(own_tools[n]) and sdk_tools[n].description == own_tools[n].description for n in own_tools)
    print(f"tool list: {len(sdk_tools)} via the Agents SDK, {len(own_tools)} via your client -- "
          f"{'IDENTICAL' if same_tools else 'DIFFERENT'} (names, descriptions, input schemas)")
    same = outcome = 0
    for c, x, y in zip(cases, sdk_out, own_out, strict=True):
        # an action's record carries a timestamp and an id: compare everything else
        norm = lambda r: (r[0], json.dumps({k: v for k, v in json.loads(r[1]).items() if k not in ("at", "action_id")}, sort_keys=True)
                          if r[1].startswith("{") and '"action_id"' in r[1] else r[1])
        ok = norm(x) == norm(y)
        both_err = not ok and x[0] and y[0]           # both failed, with different words
        same += ok
        outcome += both_err
        verdict = "IDENTICAL" if ok else "SAME OUTCOME" if both_err else "DIFFERENT"
        print(f"  {verdict:12s} {c['tool']}({json.dumps(c.get('args') or {}, ensure_ascii=False)[:50]})"
              + (f"\n               SDK: {x[1][:90]}\n               own: {y[1][:90]}" if not ok else ""))
    print(f"{same}/{len(cases)} calls identical; {outcome} failed in both clients with different messages; "
          f"{len(cases) - same - outcome} different")
    Path(ledger).unlink(missing_ok=True)
    sys.exit(0 if same_tools and same + outcome == len(cases) else 1)


if __name__ == "__main__":
    asyncio.run(main())
