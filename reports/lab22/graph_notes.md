# Lab 22 Part C — notes on the graph

## C2 — The replay trap

On resume, LangGraph re-runs the interrupted node (`gate`) **from the top** and replays the
answers already given to its earlier `interrupt()` calls in order, so any code in that node runs
again. If `gate` also executed the tool, the approved `record_match` would be executed once before
the pause and again on every resume, so the same payment would be matched twice (the reference
measured 3 planned calls → 6 executed). Our graph keeps `gate` free of side effects (it only
returns `{"decisions": ...}`), and the separate `tools` node executes each call exactly once, after
the gate has finished.

## The gate rule (TODO 1)

`needs_human`: every tool the server does not **promise** is read-only (`read_only_hint`) needs a
human, and a tool with no annotations counts as "may act". Safer than `destructive_hint` alone: a
missing or forgotten annotation fails closed (asks) instead of open (acts unasked). On the finance
server both rules pick only `record_match`.

## Step budget (TODO 4, TODO 6)

Our own budget: `state["steps"]`, model calls, max 12 (as Lab 17). Backstop: `recursion_limit =
3 × 12 + 5 = 41` super-steps (agent, gate, tools per call). LangGraph's default is 10,007 super-steps.

## Lines of code (logical lines, no comments or docstrings)

`graph_agent.py` 102 against `agent_loop.py` 95. Our loop is longer than the reference's 52
because it also carries Lab 17's verify pattern and Lab 18's defences.

## What it gave, what it hid

- **Gave:** the pause is data. `interrupt()` + checkpointer + `thread_id` + `Command(resume=...)`
  means a run waiting for a human is a saved state that could be resumed hours later (durable
  execution, T9 §6), not a blocked Python call.
- **Hid:** that the node re-runs on resume (the replay trap above), and that its counter is
  super-steps, not model calls: `recursion_limit` does not mean "12 calls".
