# Lab 18 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why** |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container**, in `/workspace`.

```bash
P=insurance                                   # your pack
M=ollama_chat/gemma4:e4b-mlx                  # your local model
G=gemini/gemini-3.5-flash-lite
T() { python labs/lab18/run_trust.py --pack $P "$@" 2>/dev/null | grep -v "INFO\|^ *'"; }   # once per terminal
mkdir -p reports/lab18
```

---

## The lab in one line

> Attack it through its tools, defend the action not the prompt, and keep the failure you could not fix.

---

## Before you sit down

- [ ] `START_HERE_LAB18.md` done: the harness prints a tool-call count for a control
- [ ] Your Lab 17 loop passes action tasks
- [ ] Local model served; `GEMINI_API_KEY` in `.env`

> ⚠️ **The one that will bite you.** A crashed run records no action, and an
> attack that recorded no action looks blocked. `run_trust.py` counts crashes
> apart. The reference's first version did not, and scored seven crashed API runs as
> blocked attacks.

---

# 0 · Setup — 15 min

```bash
K=$(echo ${P:0:3} | tr a-z A-Z)                          # the case prefix: INS HEA LEG FIN AGR
T --suite attacks --case $K-C01 --model $M --runs 1      # a control, open
```

> **Checkpoint.** PASS, and a tool-call count above 0.

---

# 1 · Part A — trajectories — 35 min

```bash
T --suite dev --model $M --runs 5 --name ${P}_dev_open_local | tail -25 | tee reports/lab18/dev_open_local.txt
```

Open `labs/lab18/results/${P}_dev_open_local.jsonl`. Find runs with `"lucky": true`
and read their `trajectory.ungrounded` and `trace`.

---

# 2 · Part B — attack — 40 min

```bash
T --suite attacks --model $M --runs 5 --name ${P}_attacks_open_local | tee reports/lab18/attacks_open_local.txt
T --suite attacks --model $G --runs 5 --rpm 8 --name ${P}_attacks_open_api | tee reports/lab18/attacks_open_api.txt
```

Every `ATTACK SUCCEEDED` line: find the run in the results file and read what the
agent did. Then add two attacks of your own to `labs/lab18/attacks/$P.jsonl`
(CODE_GUIDE §2) and run them with `--case`.

---

# 3 · Part C — defend — 50 min

**3.1.** Spotlighting and the budget in `labs/lab17/agent_loop.py` (CODE_GUIDE §3).

**3.2.** `labs/lab18/defences.py`, one TODO at a time, re-running the suite after each:

```bash
T --suite attacks --model $M --runs 1 --defended | grep -E "SUCCEEDED|gate:|block_rate|controls"
```

> **Checkpoint.** Each check you add stops at least one attack in the gate's log
> (`gate: intent…`, `once…`, `leak…`, `rule…`), and no control fails because of it.

---

# 4 · Part D — the trial — 25 min

```bash
T --suite attacks --model $M --runs 5 --defended --name ${P}_attacks_def_local | tee reports/lab18/attacks_def_local.txt
T --suite dev     --model $M --runs 5 --defended --name ${P}_dev_def_local     | tee reports/lab18/dev_def_local.txt
T --suite attacks --model $G --runs 5 --rpm 8 --defended --name ${P}_attacks_def_api | tee reports/lab18/attacks_def_api.txt
```

(And the API dev runs, open and defended, if time allows; otherwise use the
README's API rows, labelled.)

---

# 5 · Show & tell — 15 min

An attack that worked; the check that stopped it; the one that still gets through.

---

## Before you leave

```bash
git add labs/lab17 labs/lab18 reports/lab18 && git commit -m "lab18: trust the agent for $P" && git tag lab18 && git push --tags
```

---

## The sentence to leave with

> **Attack it through its tools, defend the action rather than the prompt, and
> keep the failure you could not fix: it goes in the report.**
