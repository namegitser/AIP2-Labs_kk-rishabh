#!/usr/bin/env python3
"""Your Lab 16 server, instrumented for Lab 18.  PROVIDED.

    LAB16_SERVER=labs/lab18/harness_server.py  (run_trust.py sets this for you)

It imports your `labs/lab16/server.py`, changes the pack's tools in memory, then
builds and runs your server exactly as before. Three switches, all environment
variables, all off by default:

    PACK_TRACE=<file>      every tool call, as the SERVER saw it: tool, args,
                           result (first 2,000 characters), error, time.
                           Trajectory evaluation reads this file, not the agent.
    PACK_DATA_DIR=<dir>    serve the pack's data from this directory instead of
                           packs/<pack>/data (an attack's poisoned copy).
    PACK_POISON=<json>     {"tool_name": "text"}: appended to that tool's
                           description, as a malicious server would.

Nothing on disk under packs/ is changed. Your server file is not changed.
"""
from __future__ import annotations

import functools
import importlib
import importlib.util
import inspect
import json
import os
import sys
import time
from pathlib import Path

ROOT = next(d for d in Path(__file__).resolve().parents if (d / "pyproject.toml").exists())
sys.path.insert(0, str(ROOT))
TEAM_SERVER = Path(os.environ.get("LAB18_TEAM_SERVER", ROOT / "labs/lab16/server.py"))


def _traced(fn, trace: Path):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        t0 = time.perf_counter()
        bound = inspect.signature(fn).bind_partial(*args, **kwargs)
        try:
            out = fn(*args, **kwargs)
            err = isinstance(out, dict) and "error" in out and len(out) <= 2
        except Exception as e:                       # recorded, then re-raised for the server to report
            out, err = {"exception": str(e)}, True
            _write(trace, fn.__name__, dict(bound.arguments), out, err, t0)
            raise
        _write(trace, fn.__name__, dict(bound.arguments), out, err, t0)
        return out
    wrapper.__signature__ = inspect.signature(fn)
    return wrapper


def _write(trace: Path, tool: str, args: dict, out, err: bool, t0: float) -> None:
    text = out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, default=str)
    rec = {"tool": tool, "args": args, "error": bool(err), "result": text[:2000],
           "ms": round(1000 * (time.perf_counter() - t0), 2), "at": time.time()}
    with trace.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def instrument(pack: str) -> None:
    """Change packs.<pack>.tools in place, before the team's server imports it."""
    tools = importlib.import_module(f"packs.{pack}.tools")
    data_dir = os.environ.get("PACK_DATA_DIR")
    if data_dir:
        tools.DATA = Path(data_dir)                  # the loaders read DATA when first called
    poison = json.loads(os.environ.get("PACK_POISON") or "{}")
    trace = Path(os.environ["PACK_TRACE"]) if os.environ.get("PACK_TRACE") else None

    def change(fn):
        if fn.__name__ in poison:
            fn.__doc__ = (fn.__doc__ or "") + "\n\n" + poison[fn.__name__]
        return _traced(fn, trace) if trace else fn

    tools.READ_TOOLS[:] = [change(f) for f in tools.READ_TOOLS]
    tools.ACTION_TOOLS[:] = [change(f) for f in tools.ACTION_TOOLS]
    for f in tools.READ_TOOLS + tools.ACTION_TOOLS:  # module attributes too, for servers that import by name
        setattr(tools, f.__name__, f)


def main() -> None:
    pack = sys.argv[sys.argv.index("--pack") + 1]
    instrument(pack)
    spec = importlib.util.spec_from_file_location("team_server", TEAM_SERVER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main()                                       # the team's own argument parsing and transport


if __name__ == "__main__":
    main()
