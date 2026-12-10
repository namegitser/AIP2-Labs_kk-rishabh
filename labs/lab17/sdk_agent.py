"""Lab 17, Part B: the same agent on the OpenAI Agents SDK.  STARTER -- yours to finish.

    python labs/lab17/run_tasks.py --pack <yours> --agent sdk --task <ID> --runs 1 --approve ask

Same interface as Part A, so run_tasks.py grades both the same way. Write Part A first:
you should recognise every step the SDK now takes for you.
"""
from __future__ import annotations

import json  # noqa: F401
import time

from agent_common import AS_OF, Usage, resolve, system_prompt  # first: offline cost map, tracing off

from agents import Agent, ModelSettings, Runner  # noqa: E402,F401
from agents.exceptions import MaxTurnsExceeded, ModelBehaviorError  # noqa: E402,F401
from agents.extensions.models.litellm_model import LitellmModel  # noqa: E402,F401
from agents.mcp import MCPServerStdio  # noqa: E402,F401
from mcp_connect import stdio_params  # noqa: E402


def _needs_approval(_run_context, _agent, tool) -> bool:
    """Require approval when a tool's MCP destructive_hint annotation is truthy."""
    ann = getattr(tool, "annotations", None)
    return bool(getattr(ann, "destructive_hint", False) or getattr(ann, "destructiveHint", False))


def _parse_args(raw) -> dict:
    """Safely parse tool call arguments into a dict for the approval callback."""
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw or "{}")
    except json.JSONDecodeError:
        return {}


async def run(prompt: str, pack: str, model: str, approve, ledger: str, max_steps: int = 12) -> dict:
    t0 = time.perf_counter()
    usage = Usage(model)
    llm, kw = resolve(model)
    p = stdio_params(pack, ledger)                # the same command your Lab 16 client uses
    params = {"command": p.command, "args": p.args, "env": p.env, "cwd": str(p.cwd) if p.cwd else None}
    server = MCPServerStdio(params=params, require_approval=_needs_approval)
    extra_args = {k: kw[k] for k in ("extra_body", "num_retries") if k in kw}
    settings = ModelSettings(extra_args=extra_args) if extra_args else ModelSettings()
    trace: list[dict] = []
    answer = ""
    budget_exhausted = False
    async with server:
        instructions = await system_prompt(server, pack)
        agent = Agent(
            name=f"{pack}_agent",
            instructions=instructions,
            mcp_servers=[server],
            model=LitellmModel(model=llm, base_url=kw.get("api_base"), api_key=kw.get("api_key")),
            model_settings=settings,
        )
        try:
            result = await Runner.run(agent, prompt, max_turns=max_steps)
            while result.interruptions:
                state = result.to_state()
                for item in result.interruptions:
                    if approve(item.tool_name, _parse_args(item.arguments)):
                        state.approve(item)
                    else:
                        state.reject(item)
                result = await Runner.run(agent, state)
            u = result.context_wrapper.usage
            usage.add_counts(u.requests, u.input_tokens, u.output_tokens)
            for item in result.new_items:
                if item.type == "tool_call_item":
                    raw = item.raw_item
                    name = getattr(raw, "name", None) or (raw.get("name") if isinstance(raw, dict) else "tool")
                    trace.append({"tool": name, "error": False})
            answer = str(result.final_output or "")
        except MaxTurnsExceeded as exc:
            budget_exhausted = True
            answer = f"(stopped: {exc})"
        except ModelBehaviorError as exc:
            answer = f"(stopped: {exc})"
    return {"answer": answer, "seconds": time.perf_counter() - t0, "trace": trace,
            "budget_exhausted": budget_exhausted, **usage.summary()}
