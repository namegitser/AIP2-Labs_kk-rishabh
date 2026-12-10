"""Lab 22 Part C: the Lab 17 agent, rebuilt as a LangGraph state graph.  STARTER -- yours to finish.

    python labs/lab22/graph/run_tasks.py --pack <yours> --agent graph --task <ID> --runs 1 --approve ask
    python labs/lab22/graph/run_tasks.py --pack <yours> --agent graph --runs 5

Same interface as Lab 17's agent_loop.py, same MCP server, same model call (resolve()),
same prompt, same grader. Only the orchestration changes: the loop becomes a graph.

    START -> agent --(no tool call)--------------------------> END
               |  --(tool calls, all read-only)--> tools --> agent   (or END: budget spent)
               |  --(a call needs a human)-------> gate --> tools

The `gate` node pauses the whole graph with interrupt(). run() answers the question with
approve() and resumes the graph with Command(resume=...). The model call and the tool
execution are provided: you wrote both in Lab 17.
"""
# No `from __future__ import annotations` here: LangGraph reads State's type hints at
# build time, and run_tasks.py loads this file without registering it in sys.modules, so
# string annotations cannot be resolved (NameError: 'Annotated'; every task a crash).
import json
import operator
import os
import time
import uuid  # noqa: F401  -- you will need it
from typing import Annotated, TypedDict

from agent_common import Usage, resolve, system_prompt  # first: it sets litellm's offline cost map

os.environ.setdefault("LANGSMITH_TRACING", "false")       # LangChain's tracer, off unless asked for

import litellm  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402,F401
from langgraph.graph import END, START, StateGraph  # noqa: E402,F401
from langgraph.types import Command, interrupt  # noqa: E402,F401
from mcp_connect import connect, to_openai  # noqa: E402

DENIED = ("DENIED: the human reviewer rejected this action. Do not retry it. "
          "Tell the user it was not done, and why it may have been refused.")
BAD_JSON = "ERROR: your arguments were not valid JSON. Call the tool again with a JSON object."


class State(TypedDict):
    """What flows through the graph. Each node returns only the keys it changes.

    A key with a reducer (operator.add) is APPENDED to; a key without one is REPLACED.
    """
    messages: Annotated[list[dict], operator.add]   # OpenAI-format dicts, as in Lab 17
    trace: Annotated[list[dict], operator.add]      # run_tasks counts entries with an "error" key as tool calls
    steps: int                                      # model calls so far: the step budget
    decisions: dict                                 # tool_call_id -> approved?, written by the gate


def needs_human(tool) -> bool:
    """TODO 1 -- does this MCP tool need a human at the gate?

    Decide it from tool.annotations, not from a list of names: the server is the source of
    truth. Lab 17 asked for destructive_hint. Here: anything the server does not promise is
    read-only (read_only_hint) needs a human, and a tool with no annotations counts as
    'may act'. On the course server both rules pick the same tools. Which is safer, and why?
    """
    # Safer: anything not PROMISED read-only needs a human. A missing annotation then fails
    # closed (asks) instead of open (acts unasked), which destructive_hint alone would do.
    a = tool.annotations
    return not (a and a.read_only_hint)


def _args(call: dict):
    try:
        return json.loads(call["function"]["arguments"] or "{}")
    except json.JSONDecodeError:
        return None


def build(session, tools, llm: str, llm_kwargs: dict, usage: Usage, max_steps: int):
    schemas = [to_openai(t) for t in tools]
    gated = {t.name for t in tools if needs_human(t)}

    async def agent(state: State) -> dict:                      # PROVIDED: Lab 17's TODO 2-3
        r = await litellm.acompletion(model=llm, messages=state["messages"], tools=schemas, **llm_kwargs)
        usage.add(r)
        m = r.choices[0].message
        calls = m.tool_calls or []
        msg = {"role": "assistant", "content": m.content or "",
               **({"tool_calls": [c.model_dump() for c in calls]} if calls else {})}
        return {"messages": [msg], "steps": state["steps"] + 1}

    def after_agent(state: State) -> str:
        """TODO 2 -- where next after a model call: END, "gate" or "tools"?

        The last message is the model's. No tool calls: it answered, END. Any call to a tool
        in `gated`: "gate". Otherwise straight to "tools".
        """
        calls = state["messages"][-1].get("tool_calls") or []
        if not calls:
            return END
        return "gate" if any(c["function"]["name"] in gated for c in calls) else "tools"

    def gate(state: State) -> dict:
        """TODO 3 -- ask the human, one interrupt() per gated call; return {"decisions": {...}}.

        For each tool call in the last message whose tool is in `gated` (and whose arguments
        parse), `ok = interrupt({"tool": name, "args": args})` pauses the graph; the value
        run() resumes with comes back as `ok`. Store decisions[call["id"]] = bool(ok).

        Read this before you write it: on resume, LangGraph RE-RUNS THIS NODE FROM THE TOP
        and replays the answers already given, in order. So nothing with a side effect may
        happen in here -- no tool calls, no logging that must happen once. That is why the
        questions (gate) and the actions (tools) are two nodes.
        """
        decisions = {}
        for c in state["messages"][-1].get("tool_calls") or []:
            args = _args(c)
            if c["function"]["name"] in gated and args is not None:
                decisions[c["id"]] = bool(interrupt({"tool": c["function"]["name"], "args": args}))
        return {"decisions": decisions}

    async def run_tools(state: State) -> dict:                  # PROVIDED: Lab 17's TODO 5
        out, trace = [], []
        for c in state["messages"][-1]["tool_calls"]:
            name, args = c["function"]["name"], _args(c)
            if args is None:
                text, err = BAD_JSON, True
            elif name in gated and not state["decisions"].get(c["id"]):
                text, err = DENIED, True
                trace.append({"step": state["steps"], "tool": name, "args": args, "approval": "denied"})
            else:
                if name in gated:
                    trace.append({"step": state["steps"], "tool": name, "args": args, "approval": "approved"})
                res = await session.call_tool(name, args)
                text = " ".join(getattr(x, "text", "") for x in res.content)
                err = bool(res.is_error)
                text = ("ERROR: " + text) if err else text
            trace.append({"step": state["steps"], "tool": name, "args": args, "error": err, "chars": len(text)})
            out.append({"role": "tool", "tool_call_id": c["id"], "content": text[:12000]})
        return {"messages": out, "trace": trace, "decisions": {}}

    def after_tools(state: State) -> str:
        """TODO 4 -- the step budget: back to "agent", or END once state["steps"] >= max_steps."""
        return END if state["steps"] >= max_steps else "agent"

    # TODO 5 -- the graph. g = StateGraph(State); add the three nodes ("agent", "gate",
    #   "tools"); an edge START -> "agent"; conditional edges from "agent" (after_agent,
    #   ["gate", "tools", END]) and from "tools" (after_tools, ["agent", END]); an edge
    #   "gate" -> "tools". Compile it WITH a checkpointer: interrupt() needs somewhere to
    #   pause the graph into. return g.compile(checkpointer=InMemorySaver())
    g = StateGraph(State)
    g.add_node("agent", agent)
    g.add_node("gate", gate)
    g.add_node("tools", run_tools)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", after_agent, ["gate", "tools", END])
    g.add_conditional_edges("tools", after_tools, ["agent", END])
    g.add_edge("gate", "tools")
    return g.compile(checkpointer=InMemorySaver())


async def run(prompt: str, pack: str, model: str, approve, ledger: str, max_steps: int = 12) -> dict:
    """Run one task. `approve(tool_name, args) -> bool` is the human at the gate."""
    usage = Usage(model)
    llm, llm_kwargs = resolve(model)
    t0 = time.perf_counter()
    async with connect(pack=pack, ledger=ledger) as s:
        tools = (await s.list_tools()).tools
        graph = build(s, tools, llm, llm_kwargs, usage, max_steps)
        state = {"messages": [{"role": "system", "content": await system_prompt(s, pack)},
                              {"role": "user", "content": prompt}],
                 "trace": [], "steps": 0, "decisions": {}}
        # TODO 6 -- run the graph and answer its questions.
        #   config = {"configurable": {"thread_id": <a fresh uuid string>}, "recursion_limit": ...}
        #     thread_id names this run's checkpoints. recursion_limit counts super-steps
        #     (node runs), not model calls; LangGraph's default is 10,007. Set a backstop
        #     a little above what max_steps model calls can need (agent + gate + tools each).
        #   result = await graph.ainvoke(state, config)
        #   While result.get("__interrupt__"): q = result["__interrupt__"][0].value is what
        #   your gate asked; resume with
        #     result = await graph.ainvoke(Command(resume=approve(q["tool"], q["args"])), config)
        # each model call is at most 3 super-steps (agent, gate, tools): 3 * max_steps + slack
        config = {"configurable": {"thread_id": str(uuid.uuid4())}, "recursion_limit": 3 * max_steps + 5}
        result = await graph.ainvoke(state, config)
        while result.get("__interrupt__"):
            q = result["__interrupt__"][0].value
            result = await graph.ainvoke(Command(resume=approve(q["tool"], q["args"])), config)
    last = result["messages"][-1]
    done = last["role"] == "assistant" and not last.get("tool_calls")
    return {"answer": last["content"] if done else "(stopped: step budget exhausted)", "steps": result["steps"],
            "trace": result["trace"], "seconds": time.perf_counter() - t0, "budget_exhausted": not done,
            **usage.summary()}
