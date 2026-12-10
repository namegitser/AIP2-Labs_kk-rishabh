#!/usr/bin/env python3
"""Lab 17's runner, with one more agent: `--agent graph`.  PROVIDED.

    python labs/lab22/graph/run_tasks.py --pack insurance --agent graph --runs 5
    python labs/lab22/graph/run_tasks.py --pack insurance --agent loop  --runs 5    # Lab 17's loop, same sitting
    python labs/lab22/graph/run_tasks.py --pack insurance --agent graph --task INS-04 --runs 1 --approve ask

Everything else is labs/lab17/run_tasks.py, unchanged and imported, not copied: the same
tasks, the same fresh server and ledger per task run, the same grader, the same summary.
So a difference between `graph` and `loop` is the orchestration, nothing else.

--agent graph   labs/lab22/graph/graph_agent.py   (yours)
--agent loop    labs/lab17/agent_loop.py          (yours, from Lab 17)
--agent sdk     labs/lab17/sdk_agent.py           (yours, from Lab 17)
--agent <path>  any module with `async def run(prompt, pack, model, approve, ledger) -> dict`

Results go to labs/lab22/graph/results/ (Lab 17's results folder is left alone).
"""
from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(d for d in HERE.parents if (d / "pyproject.toml").exists())
LAB17 = ROOT / "labs/lab17"

_spec = importlib.util.spec_from_file_location("lab17_run_tasks", LAB17 / "run_tasks.py")
rt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rt)

AGENTS = {"graph": HERE / "graph_agent.py", "loop": LAB17 / "agent_loop.py", "sdk": LAB17 / "sdk_agent.py"}
_load = rt.load_agent
rt.load_agent = lambda name: _load(str(AGENTS.get(name, name)))
rt.HERE = HERE                   # run_tasks writes to HERE / "results"

if __name__ == "__main__":
    asyncio.run(rt.main())
