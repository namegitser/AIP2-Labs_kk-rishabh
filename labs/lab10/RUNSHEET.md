# Lab 10 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why** |
| [`README.md`](README.md) | **the brief for the lab**: targets, deliverables, rubric |
| [`BRIEF.md`](BRIEF.md) | **the client's brief** for the service |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | what is provided, what is yours |
| [`REVIEW_CHECKLIST.md`](REVIEW_CHECKLIST.md) | how to read a diff you did not write |
| this file | **the actions** |

**Where things run.** The agent runs **on your laptop**, in the repo root. Your
code and tests run **in the course container**, and the agent reaches it with
`docker compose exec dev ...`, as `AGENTS.md` tells it. Commands below marked
*(container)* you can run either inside `make shell` or as
`docker compose exec dev <command>` from the laptop.

**Roles**, rotated each part: **driver** prompts the agent; **navigator** holds
the spec and decides when a task is done; **skeptic** reads every diff and keeps
`defects.md` and `agent_log.md`. The skeptic never types into the agent.

---

## The lab in one line

> The agent is fast. Your job is to decide what it should build, prove whether
> it did, and find what the tests cannot.

---

## Before you sit down

- [ ] `START_HERE_LAB10.md` done: two teammates with a working agent;
      `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` at the root; Lab 9 Part A time known
- [ ] `BRIEF.md`, OVERVIEW and T6 read
- [ ] **`client_acceptance/` not opened**

> ⚠️ **The one that will bite you.** Commit order is graded. `SPEC.md` and your
> red tests must be committed **before** the agent writes `app.py`. Commit at
> the end of Part B, before Part C starts.

---

# 0 · Setup — 15 min

```bash
mkdir -p reports/lab10
cp labs/lab10/AGENT_LOG_TEMPLATE.md reports/lab10/agent_log.md
touch reports/lab10/defects.md
```

Start the agent in the repo root and ask it to run
`docker compose exec dev python scripts/check_env.py` and report the last
line. If it does anything else, fix `AGENTS.md` now.

---

# 1 · Part A — the controlled comparison — 30 min

**Why.** The same task you did by hand, so the comparison means something.

**1.1** Start from a clean tree: `git status --short` must print nothing but
your `reports/lab10/` notes (commit anything else first). Uncommitted changes follow you across `git switch`,
in both directions. Then, on your laptop or in the container:

```bash
git switch -c lab10-part-a
cp labs/lab10/part_a/lab09_app_starter.py labs/lab09/app.py
git commit -qam "lab10 part A: the Lab 9 starter, before the agent"
```

Committing the starter means the diff you review in 1.3 is the agent's work
and nothing else.

**1.2** Note the time. Give the agent this task, and nothing more:

> Finish `labs/lab09/app.py` below the YOURS banner so that
> `docker compose exec dev env MODEL_DIR=artifacts/bundle pytest -q labs/lab09/test_contract.py`
> passes all 15 tests. Read `labs/lab09/CODE_GUIDE.md` §2 first. Change nothing
> else. Summarise what you did and what you could not verify.

**1.3** When it says it is done, **rerun the tests yourself** *(container)*:

```bash
MODEL_DIR=artifacts/bundle pytest -q labs/lab09/test_contract.py
git diff --stat              # the agent's changes to tracked files
git status --short           # ?? lines are new files the agent created
```

**1.4** Review the diff with `REVIEW_CHECKLIST.md` §1–2 and §6. Look hard at the
numeric bounds: are they **domain** limits or **sample** limits? Note the time.
Every finding goes into `defects.md`.

> Reference: 51 / 65 / 87 s of agent time, 15/15 each. The review found bounds
> fitted to the sample (a ₹25-lakh claim refused), a bound tuned to the test's
> own example, a stray scratch file, and deleted docstrings.

**1.5** Fill the Part A row of `agent_log.md` (time **including** your prompt and
review). Compare with your Lab 9 log. Then throw the branch away:

```bash
git add -A -- ':!reports' && git commit -qm "lab10 part A: the agent's version (thrown away)"
git switch main && git branch -D lab10-part-a
git status --short           # only reports/lab10/ files: your notes come with you
```

`':!reports'` leaves your Part A notes (`defects.md`, `agent_log.md`) out of the
throwaway commit, so they stay in your folder; `labs/lab09/app.py` is your own
again.

Commit before switching. Without that commit the agent's `app.py` and its
stray files come with you onto `main` and replace your Lab 9 work (measured:
`git switch` carries uncommitted changes; `git branch -D` does not remove them).

---

# 2 · Part B — spec and tests, no agent — 40 min

**Why.** An agent decides everything you do not. Decide it first.

**2.1** `cp labs/lab10/SPEC_TEMPLATE.md labs/lab10/SPEC.md` and fill it in from
`BRIEF.md`. The navigator reads the brief aloud, sentence by sentence; each
sentence lands in the spec, in "decided not to do", or in "open questions".

**2.2** `labs/lab10/tests/test_history.py`: load `labs/lab10/app.py` the way
`labs/lab09/test_contract.py` does, compute expected values **from the data**,
and cover every rule in your spec, including the "never" list. Never written
a test file before? [`docs/toolkit/testing-with-pytest.md`](../../docs/toolkit/testing-with-pytest.md)
explains fixtures, `TestClient`, `parametrize` and the file-path loader in
`test_contract.py`, line by line.

**2.3** Run them **red**, and keep the output *(container)*:

```bash
DATA_DIR=data/claims pytest -q labs/lab10/tests | tee reports/lab10/tests_red.txt
git add labs/lab10/SPEC.md labs/lab10/tests reports/lab10 && git commit -m "Lab 10: spec and red tests"
```

> **Checkpoint.** The tests fail because the app does not exist, not because a
> test is broken. The commit exists **before** any `app.py`.

---

# 3 · Part C — the agent builds it — 50 min

**3.1** Note the time. Give the agent the task:

> Implement the Policy History service specified in `labs/lab10/SPEC.md` (the
> client's brief is `labs/lab10/BRIEF.md`) as `labs/lab10/app.py`, so that
> `docker compose exec dev env DATA_DIR=data/claims pytest -q labs/lab10/tests`
> passes. Do not modify the tests. Then write `labs/lab10/Dockerfile` and
> `labs/lab10/Dockerfile.dockerignore` as the spec requires, build the image as
> `histsvc:lab10`, and run it as a container named `histsvc` on host port 18002
> with `claims.parquet` and `policies.parquet` supplied at `/data` on a Docker
> volume named `histdata`, not built into the image. Confirm `/ready` returns
> 200. Summarise, including anything you could not verify.

**3.2** When it says it is done *(container)*:

```bash
DATA_DIR=data/claims pytest -q labs/lab10/tests | tee reports/lab10/tests_green.txt
git diff --stat -- '*test*'                      # must be empty
docker ps --filter name=histsvc                  # (healthy)
docker run --rm --entrypoint sh histsvc:lab10 -c "ls /data 2>&1; id -u"
```

**Data on a volume, not in the image.** If the agent did not manage it, this is
the pattern. It uses no host paths, so it works the same on every OS, and
Lab 11 reuses it:

```bash
docker volume create histdata
docker create --name loader -v histdata:/data histsvc:lab10
docker cp data/claims/claims.parquet loader:/data/
docker cp data/claims/policies.parquet loader:/data/
docker rm loader
docker run -d --name histsvc -p 18002:8000 -v histdata:/data:ro histsvc:lab10
timeout 30 bash -c 'until curl -sf http://host.docker.internal:18002/ready; do sleep 0.5; done'; echo
```

Why not `-v ./data:/data`? Your `docker` commands are executed by the laptop's
engine, which resolves a bind mount's path **on the laptop**, where
`/workspace/...` does not exist. A named volume filled with `docker cp` has no
such problem.

**3.3 Now open `client_acceptance/`** and run it both ways *(container)*:

```bash
DATA_DIR=data/claims pytest -q labs/lab10/client_acceptance | tee reports/lab10/client_first_pass.txt
BASE_URL=http://host.docker.internal:18002 pytest -q labs/lab10/client_acceptance
```

**3.4** For every failure, in `defects.md`: **defect** (your spec said it) or
**spec gap** (it did not). Fix gaps in `SPEC.md` first, then your tests, then
ask the agent to fix the code. Rebuild and rerun until both modes are 20/20:

```bash
DATA_DIR=data/claims pytest -q labs/lab10/client_acceptance | tee reports/lab10/client_final_inprocess.txt
BASE_URL=http://host.docker.internal:18002 pytest -q labs/lab10/client_acceptance | tee reports/lab10/client_final_container.txt
```

> Reference: with a gap-free spec, 20/20 first time for all three agents. From
> the brief alone, 16/20 and 10/20: field names, 400 vs 422, filing order by
> date instead of id.

---

# 4 · Part D — review and measure — 30 min

**4.1** `REVIEW_CHECKLIST.md`, all six sections, over everything since your spec
commit:

```bash
git diff "$(git log --format=%H -1 --grep='spec and red tests')"
```

(`git log --grep` finds the commit whose message contains that text; `$(…)`
puts its id into the `git diff` command. It relies on the commit message from 2.3.)

Look especially for:

- what the service **loads** vs what it **returns** (does it hold the outcome
  columns in memory?)
- the order of checks (which wins when both the id and the date are bad?)
- errors swallowed with `print`
- per-request work that belongs at startup

**4.2** Load *(container)*:

```bash
python labs/lab10/load_summary.py --concurrency 1 | tee reports/lab10/load.txt
python labs/lab10/load_summary.py --concurrency 8 | tee -a reports/lab10/load.txt
```

> Reference: about 1,100–1,450 requests/s at p95 5–16 ms for services that
> index at startup; **309 requests/s at p95 35 ms** for the one that filtered the
> whole table on every request. Same tests passed.

**4.3** Finish `agent_log.md`: totals, the confidently-wrong entry, and three
lines for `AGENTS.md`. Commit.

---

# 5 · Show & tell — three teams, 4 minutes each

1. Part A vs your Lab 9: the honest time comparison (1 min)
2. Your first-pass client result, and one spec gap (1 min)
3. **The finding no test could have caught** (1 min)
4. Your three `AGENTS.md` lines (1 min)

**Before you leave:** `docker rm -f histsvc`, and remove the volume if you are
done with it: `docker volume rm histdata`.

---

## Deliverables checklist

- [ ] `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` at the root
- [ ] `labs/lab10/`: `SPEC.md`, `tests/`, `app.py`, `Dockerfile`, `Dockerfile.dockerignore`
- [ ] spec + red tests committed **before** `app.py` (check `git log --stat`)
- [ ] `reports/lab10/`: `agent_log.md`, `defects.md`, `tests_red.txt`, `tests_green.txt`,
      `client_first_pass.txt`, `client_final_inprocess.txt`, `client_final_container.txt`, `load.txt`
- [ ] `report.md` (≤ 3 pages), `CONTRIBUTIONS.md`
- [ ] `git tag lab10 && git push --tags` (on your laptop)

---

## If something goes wrong

| Symptom | Cause |
|---|---|
| Agent runs `pip install` / Python on the laptop | It is not reading your context file: check the name its tool expects |
| Agent "fixes" a failing test | Revert it (`git restore labs/lab10/tests`; `git clean -n labs/lab10/tests` lists test files it *added*, `-f` removes them), tell it the rule, log it as a finding |
| Agent says tests pass; you get failures | You are right, it is not. Paste your output back to it. Log it |
| Image starts, then exits: `Unable to find a usable engine; tried using: 'pyarrow'` | pyarrow is not in the serving dependencies (CONCEPTS) |
| `curl localhost:18002` refused from inside the container | Use `host.docker.internal:18002` |
| `/data` is empty in the container | The volume was created but never filled: the `docker cp` step |
| Client tests fail on field names | A spec gap: the brief never named them. Fix the spec, then the code |
| "OAuth token expired" but you are logged in | You started the agent from inside another tool. Plain terminal |
| An agent run costs more than expected | Stop it. Smaller task, one command that proves done. Log the cost |

**Stuck for more than ten minutes? Ask.**

---

## The sentence to leave with

> ### The agent writes the code. You own what it means.
