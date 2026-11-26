#!/usr/bin/env python3
"""Lab 16: your team's own MCP client.  STARTER -- finish the four TODOs.

    python labs/lab16/client.py --pack finance tools
    python labs/lab16/client.py --pack finance call validate_gstin '{"gstin": "33XUGCK5579A1ZV"}'
    python labs/lab16/client.py --pack finance --url http://127.0.0.1:18090/mcp tools
    python labs/lab16/client.py --pack finance read pack://finance/readme
    python labs/lab16/client.py --pack finance as-openai        # the tool list as an LLM sees it

`as-openai` prints what Lab 17's hand-built loop sends the model: the MCP tool
list converted by mcp_connect.to_openai.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(next(d for d in Path(__file__).resolve().parents if (d / "pyproject.toml").exists()) / "labs/lab16"))
from mcp_connect import connect, to_openai  # noqa: E402


def show(res) -> str:
    sc = res.structured_content
    body = sc["result"] if isinstance(sc, dict) and set(sc) == {"result"} else sc
    if body is None:
        body = " ".join(getattr(c, "text", "") for c in res.content)
    return ("ERROR: " if res.is_error else "") + (body if isinstance(body, str) else json.dumps(body, indent=1, ensure_ascii=False))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--url")
    ap.add_argument("cmd", choices=["tools", "call", "read", "prompt", "as-openai"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    async with connect(pack=a.pack, url=a.url) as s:
        if a.cmd == "tools":
            for t in (await s.list_tools()).tools:
                kind = "ACTION" if (t.annotations and t.annotations.destructive_hint) else "read"
                params = ", ".join((t.input_schema or {}).get("properties", {}).keys())
                first_line = (t.description or "").splitlines()[0] if t.description else ""
                print(f"[{kind:6s}] {t.name}({params}) -- {first_line}")
        elif a.cmd == "call":
            params = json.loads(a.args[1]) if len(a.args) > 1 else {}
            res = await s.call_tool(a.args[0], params)
            print(show(res))
        elif a.cmd == "read":
            r = await s.read_resource(a.args[0])
            print(r.contents[0].text)
        elif a.cmd == "prompt":
            p = await s.get_prompt(a.args[0])
            print(p.messages[0].content.text)
        elif a.cmd == "as-openai":
            print(json.dumps([to_openai(t) for t in (await s.list_tools()).tools], indent=1, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
