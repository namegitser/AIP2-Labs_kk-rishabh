# Lab 10 — the code: what is provided, and what is yours

**This lab is about the process more than the code.** The agent writes most of
the code. Your team writes the spec and the tests first, instructs the agent,
and reviews every line it produces. You are graded on the evidence.

| File | Status | Part |
|---|---|---|
| `AGENTS.md` | **provided template**: copy to the repo root as `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`; fill in "This team" | 0 |
| `BRIEF.md` | **provided**: the client's request for the Policy History service | B |
| `SPEC_TEMPLATE.md` | **provided**: copy to `SPEC.md` and fill it in **before** any agent code | B |
| `tests/test_history.py` | **yours, before any agent code**: the spec, executable | B |
| `app.py`, `Dockerfile`, `Dockerfile.dockerignore` | **the agent's**, reviewed by you | C |
| `client_acceptance/` | **provided, do not open before Part C**; do not edit | C |
| `REVIEW_CHECKLIST.md` | **provided** | A, D |
| `AGENT_LOG_TEMPLATE.md` | **provided**: copy to `reports/lab10/agent_log.md` | all |
| `part_a/lab09_app_starter.py` | **provided**: Lab 9's `app.py` starter, for Part A | A |
| `load_summary.py` | **provided**: loads `GET /policies/{id}/summary` and reports the latency percentiles | D |

---

## 1 · Where agents run, and how they reach the course environment

Coding agents (Claude Code, Codex, Gemini CLI) run **on your laptop**, not in
the course container: they need Node and your login, and the container has
neither. Your code and tests still run **in the container**, so the agent must
run every Python command as `docker compose exec dev <command>`. `AGENTS.md`
tells it so, along with the other rules of this repository.

| Agent | Reads | Start it in the repo root with |
|---|---|---|
| Claude Code | `CLAUDE.md` | `claude` |
| Codex CLI | `AGENTS.md` | `codex` |
| Gemini CLI | `GEMINI.md` | `gemini` |
| a chat UI (ChatGPT, Claude.ai, Gemini) | nothing: paste `AGENTS.md` first | copy-paste, and you run every command yourself |

> **Access.** University-provisioned access is announced on the course
> channel. The chat-UI route always works and is a legitimate way to do this
> lab: it is slower, and your log will show it.

> **Measured trap.** An agent started from inside another tool's terminal can
> inherit that tool's environment variables and fail to authenticate
> ("OAuth access token has expired" while you are logged in). Start agents from
> a plain terminal.

---

## 2 · Part A: the controlled comparison

The same task you did by hand in Lab 9 Part A: finish `labs/lab09/app.py` below
the `YOURS` banner until `test_contract.py` passes 15/15. Work on a branch so
your Lab 9 code is untouched:

```bash
git switch -c lab10-part-a
cp labs/lab10/part_a/lab09_app_starter.py labs/lab09/app.py      # Lab 9's starter, unchanged
```

Then give the agent the task, time it to green, **rerun the tests yourself**,
and review the diff with `REVIEW_CHECKLIST.md`. Compare with your Lab 9 time
log. Throw the branch away afterwards: `git switch main && git branch -D lab10-part-a`.

---

## 3 · Part B: the spec and the tests (no agent yet)

`SPEC.md` from `SPEC_TEMPLATE.md`; `tests/test_history.py` from the spec. The
tests must:

- load `labs/lab10/app.py` in-process with FastAPI's `TestClient`, with
  `DATA_DIR=data/claims` (copy the loader pattern from `labs/lab09/test_contract.py`)
- compute expected values **from the data**, not from the service
- **fail before the agent starts** (red), for the right reason: the app does
  not exist yet

```bash
DATA_DIR=data/claims pytest -q labs/lab10/tests     # red now; green after Part C
```

---

## 4 · Part C: the agent implements; then the client's tests

The agent writes `app.py`, `Dockerfile` and `Dockerfile.dockerignore` to make
**your** tests pass, then builds and runs the image with the data on a volume
(RUNSHEET §3.2 shows the pattern).

Only then open `client_acceptance/` and run it, in-process and against the
container:

```bash
DATA_DIR=data/claims pytest -q labs/lab10/client_acceptance
BASE_URL=http://host.docker.internal:18002 pytest -q labs/lab10/client_acceptance
```

Every client test that fails is either a **defect** (your spec said it, the
agent did not do it) or a **spec gap** (your spec never said it). Classify each
one in `defects.md`. The distinction is the point of the lab.

---

## 5 · Part D: review and measure

- `REVIEW_CHECKLIST.md`, section by section, on the full diff
- `reports/lab10/defects.md`: every finding, and who found it
- `reports/lab10/agent_log.md`: time, tokens, cost, outcome, per task
- the comparison table: Part A (agent) vs your Lab 9 Part A (by hand); Part C
  first-pass client acceptance vs final
