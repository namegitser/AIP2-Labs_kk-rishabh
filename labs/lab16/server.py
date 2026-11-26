"""Lab 16: an MCP server for your team's domain pack.  STARTER -- yours to finish.

    python labs/lab16/server.py --pack insurance                      # stdio (a client launches it)
    python labs/lab16/server.py --pack insurance --http --port 18090  # streamable HTTP at /mcp

As given, this runs: it exposes the pack's functions as tools with nothing else.
Run the contract test against it and read what fails:

    python labs/lab16/contract_test.py --pack <your pack>

Then make five decisions, TODO 1-5 below. Each one is a check in the contract test.
Lab 17's agents use THIS server, so what you decide here is what they get.
"""
from __future__ import annotations

import argparse
import functools
import importlib
import inspect
import sys
from pathlib import Path

ROOT = next(d for d in Path(__file__).resolve().parents if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT))

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402,F401  -- TODO 2
from mcp.types import ToolAnnotations  # noqa: E402,F401  -- TODO 1

PACKS = ["insurance", "healthcare", "legal", "finance", "agritech"]


def _wrap_errors(fn):
    """Convert returned error dicts/lists into ToolError while keeping signature."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        out = fn(*args, **kwargs)
        if isinstance(out, dict) and "error" in out and len(out) <= 2:
            extra = [f"{k}: {v}" for k, v in out.items() if k != "error"]
            msg = f"{out['error']} ({', '.join(extra)})" if extra else str(out["error"])
            raise ToolError(msg)
        if isinstance(out, list) and len(out) == 1 and isinstance(out[0], dict) and "error" in out[0]:
            raise ToolError(str(out[0]["error"]))
        return out
    wrapper.__signature__ = inspect.signature(fn)
    return wrapper


def build(pack: str) -> MCPServer:
    tools = importlib.import_module(f"packs.{pack}.tools")
    srv = MCPServer(
        name=f"aip2-{pack}",
        version="0.1",
        instructions=(
            "Use the tools for every fact, ID, and calculation; never guess. "
            "Read the policy first, verify every condition, and act only when asked."
        ),
    )

    read_ann = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)
    action_ann = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=False, open_world_hint=False)

    desc_overrides = {
        "get_vendor": (
            "Look up one vendor's master record (name, PAN, GSTIN, KYC validity, bank IFSC) "
            "by vendor_id (e.g. 'V-01'; call list_vendors first if you only have the vendor name)."
        ),
    }

    for fn in tools.READ_TOOLS + tools.ACTION_TOOLS:
        ann = action_ann if fn in tools.ACTION_TOOLS else read_ann
        desc = desc_overrides.get(fn.__name__) or inspect.getdoc(fn) or ""
        srv.add_tool(_wrap_errors(fn), description=desc, annotations=ann)

    readme_path = ROOT / "packs" / pack / "README.md"

    @srv.resource(f"pack://{pack}/readme", name=f"{pack}_readme", mime_type="text/markdown")
    def read_pack_readme() -> str:
        return readme_path.read_text(encoding="utf-8")

    @srv.prompt(name=f"{pack}_assistant")
    def pack_assistant() -> str:
        return (
            f"You are the {pack} operations assistant. Use the tools for every fact, ID, "
            "and calculation—never guess. State clearly what is missing or invalid, and "
            "call an action tool only when asked and every policy condition holds."
        )

    return srv


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", choices=PACKS, required=True)
    ap.add_argument("--http", action="store_true", help="streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18090)
    a = ap.parse_args()
    srv = build(a.pack)
    if a.http:
        srv.run("streamable-http", host=a.host, port=a.port)
    else:
        srv.run("stdio")


if __name__ == "__main__":
    main()
