# Lab 22 — Runsheet

**Follow this top to bottom: sections 2, 3 and 4 run at the same time, one
teammate each.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

**Commands run in three places today, and each block says which.**

- **Colab**: the fine-tune (Part A), in a browser tab.
- **On the laptop, in your Module 1 repo's `.venv`**, exactly as in Lab 14: the
  harness (Part A) and the self-improving loop (Part B). The course container
  has no Module 1 code.
- **Inside the course container**, in `/workspace`: the graph (Part C) and the
  decision (Part D), as in Lab 17.

Ollama runs natively on every laptop. Coding agents allowed: the skeptic keeps
`reports/lab22/agent_log.md`.

---

## The lab in one line

> Four changes, each scored on data it never saw. Keep at most one.

---

## Before you sit down

- [ ] `START_HERE_LAB22.md` done: LangGraph in the container, `qwen2.5:3b`
      pulled, both training sets built, a Google account that gets a T4
- [ ] Tracks agreed: who runs A + B, who runs C, who runs D (README, "Who does
      what"); a second Google account for the hold-out training run
- [ ] OVERVIEW read; T11 skimmed, §1 and §3 read
- [ ] Laptops plugged in; heavy apps closed. Each laptop runs one measurement
      at a time

> ⚠️ **The one that will bite you.** Waiting to start Colab. Its time on a T4
> was never measured, and it is the one thing at the end you cannot hurry. The
> notebook goes first, before anybody writes a line of code.

---

# 0 · Setup — 5 min

**0.1 — Teammate 1, on the laptop**, in the terminal you will use for Parts A
and B:

```bash
export M1=~/path/to/your-module1-repo          # has aip/, labs/lab1/, data/eval/
export AIP2=~/path/to/your-aip2-team-repo      # this repo
cd $M1 && mkdir -p $AIP2/reports/lab22
ls $AIP2/reports/lab22/train_set $AIP2/reports/lab22/train_set_holdout    # START_HERE §3
ollama list | grep -E "qwen2.5:3b|granite4|qwen3.5:9b"
```

**0.2 — Teammates 2 and 3, inside the container:**

```bash
P=insurance                                   # your pack
M=ollama_chat/gemma4:e4b-mlx                  # your Lab 17 local model
python -c "import importlib.metadata as m; print(m.version('langgraph'))"   # 1.2.22
python labs/lab16/contract_test.py --pack $P | tail -1                      # N/N checks pass
curl -s $OLLAMA_HOST/v1/models | grep -o '"id":"[^"]*"'
mkdir -p reports/lab22
```

> **Checkpoint.** `1.2.22`, the contract green, your model listed. If
> `langgraph` is missing, START_HERE §1 was not done on this laptop: `git pull`
> and `make rebuild` on the laptop, now, while the others carry on.

---

# 1 · Part A — start the fine-tune, score the base — 10 min

*Teammate 1. A second teammate starts the hold-out run (1.3) in their own
Google account at the same time.*

**1.1 — `A1`. Open the notebook.** In Colab: File → Upload notebook →
`labs/lab22/finetune/finetune_colab.ipynb`. Runtime → Change runtime type →
**T4 GPU**. Read the sovereignty cell. Write down what it asks you to.

**1.2 — Run the cells in order.** Step 1 shows the GPU; step 2 installs Unsloth
and prints versions (copy them into `reports/lab22/colab.md`); step 3 asks for
`train.jsonl` and `valid.jsonl` from `reports/lab22/train_set/`.

> **Checkpoint.** Step 4 prints `template OK: identical layout to what Ollama
> will serve`. If its assertion fails, stop: the training text would not match
> what the harness sends. Do not edit the assertion; tell us.

Then let steps 5 to 11 run. Keep the tab open and the laptop awake. Step 6
prints the wall time, the peak GPU memory and the losses: they go in
`colab.md`. The reference's equivalent, on a Mac, not a T4: 98.9 min on a
shared GPU, 7.6 GB, val loss 0.757 → 0.004.

**1.3 — The hold-out run, second account.** The same notebook, with
`train.jsonl` and `valid.jsonl` from `reports/lab22/train_set_holdout/`, and
`max_steps=50` in step 6 (400 examples, not 800). The reference's took 2,737 s
(46 min) on the Mac. If your team has only one account, use the reference's
hold-out row in the README and label it. Teammate 1 sends the hold-out teammate
the two files from `reports/lab22/train_set_holdout/` by a shared drive, a USB
stick or AirDrop, not git (they must not be committed); the hold-out GGUF
(1.9 GB) comes back to teammate 1 the same way for §5.

**1.4 — `A2`. The base model, while Colab trains.** On the laptop, in the
Module 1 repo, through `per_ticket.py`, which runs the unchanged harness and
also keeps each ticket's result:

```bash
cd $M1
PER_TICKET_OUT=$AIP2/reports/lab22/base_tickets.json \
  .venv/bin/python $AIP2/labs/lab22/finetune/per_ticket.py \
  $AIP2/labs/lab14/harness.py --model ollama/qwen2.5:3b --ctx 8192 \
  --extractor solutions.lab1_extract --save $AIP2/reports/lab22/base.json
ollama stop qwen2.5:3b
```

> **Checkpoint.** Reference: field **0.801** (0.800 if one ticket goes the
> other way), record 0.183; hi-en 0.743 / 0.118; `needs_review` 2; 106 s for
> 120 tickets on the reference Mac alone (344 s when it was shared). Your Lab 14
> numbers for other models are your comparison rows.

> **Done when:** both notebooks training, `colab.md` started, `base.json` and
> `base_tickets.json` written. The base run (one harness run, 2–6 minutes) may
> finish after Part B has started: that is the plan.

---

# 2 · Part B — a loop that improves its own prompt — 120 min

*Teammate 1, on the laptop, in the Module 1 `.venv`, between Colab checks.*

**2.1 — `B1`. TODO 1 and TODO 2** in `labs/lab22/improve/improve.py`
(CODE_GUIDE §5): the message to the optimiser, and the rule that keeps a
candidate. Until both are written the script stops before its first model call.

**2.2 — `B2`. One run**, the reference's main configuration: granite4 extracts,
qwen3.5:9b proposes, append mode, feedback and acceptance on all 60 dev tickets:

```bash
cd $M1
.venv/bin/python $AIP2/labs/lab22/improve/improve.py \
    --model ollama/granite4:latest --ctx 8192 \
    --optimiser ollama/qwen3.5:9b --opt-no-think --opt-ctx 16384 \
    --rounds 5 --mode append --select dev --seed 1 \
    --save $AIP2/reports/lab22/improve_granite_dev_s1.json \
  | tee $AIP2/reports/lab22/improve_granite_dev_s1.txt
```

> **Checkpoint.** `round 0  dev field 0.848 record 0.267`. Granite4 is
> deterministic here: the reference got exactly that in all 6 runs, and test
> 0.805 / 0.183, Lab 14's number. If round 0 differs, your extractor or your
> Module 1 differs, and round 0 is still your baseline.

A run is about 640 model calls (636 extractor, 5 optimiser) and 14 minutes on
the reference, alone or shared (13.7 and 14.2 min); each optimiser call took 15
to 30 s for qwen3.5:9b. On a slower laptop, allow twice that; the `.partial`
file keeps the rounds if it dies.

- **8 or 16 GB laptop** (no `qwen3.5:9b`): leave out `--optimiser` and the `--opt-*` flags, and granite4
  rewrites its own rules (one context size for both). Not measured in the
  reference: say so.
- **The strong model instead:** `--model ollama/gemma4:e4b-mlx --no-think --ctx
  8192 --opt-no-think --opt-ctx 8192` (gemma4 optimises itself). Of the
  reference's four gemma4 runs (one with `--mode rewrite`), three accepted
  nothing. When nothing is accepted, the test check
  is skipped: that is a result, not a failure.

**2.3 — Read it.** For each round: the dev score, ACCEPT or reject, and the rules
the optimiser wrote (`rounds[*].prompt` in the JSON). Then the test line: dev gain
against test gain, each with its interval; Hinglish separately; the cost line.

> **Checkpoint.** Reference, granite4: one round of five accepted; dev +0.010
> [-0.017, 0.040]; test 0.805 → **0.835**, **+0.030 [0.008, 0.052]**; Hinglish
> -0.007 to +0.037 across runs, intervals of about ±0.05 to ±0.07.

**2.4 — `B3`. A second run, while you read the first.** The same command with
`--select split` (failures shown from 30 dev tickets, acceptance judged on the
other 30), saved as `improve_granite_split_s1`. Or `--seed 2`. Round 0, scored
again, is your noise floor.

> **Checkpoint.** Reference: split s1, test +0.015 [-0.014, 0.043]; seed 2,
> dev +0.004 → test +0.015 [-0.005, 0.035]. Same direction, smaller, and the
> intervals cross zero.

**What one or two runs can show.** Whether the accepted rules carried to test,
and what the loop costs. Not a small gain established: the reference's dev
intervals never excluded zero, and only one of its test intervals did.

> **Done when:** two runs saved, the accepted rules quoted, dev gain vs test
> gain in a table, the cost per run and per production call (the prompt grew).

---

# 3 · Part C — the same agent in LangGraph — 120 min

*Teammate 2, inside the container.*

```bash
R() { python labs/lab22/graph/run_tasks.py --pack $P "$@" 2>/dev/null | grep -v "INFO\|^ *'"; }   # once per terminal
```

**3.1 — `C1`. TODO 1–6** in `labs/lab22/graph/graph_agent.py` (CODE_GUIDE §6).
The model call and the tool execution are provided: you wrote both in Lab 17.

**3.2 — One action task, with you at the gate** (INS-04 for insurance; one of
your pack's action tasks otherwise):

```bash
R --agent graph --model $M --task INS-04 --runs 1 --approve ask  | tee reports/lab22/graph_ask.txt
R --agent graph --model $M --task INS-04 --runs 1 --approve deny | tee reports/lab22/graph_deny.txt
```

> **Checkpoint.** One question, for the action tool only; the run resumes; one
> action in the ledger; PASS. With `deny`: no action, and the answer says it
> was refused. Reference (INS-04, Gemini): 5–6 model calls, 1 approval, one
> referral per run; with `deny`, 6 calls, 1 denial, no action. Locally (gemma4,
> the rehearsal): 3 calls, 1 approval, 1 referral, PASS; with `deny`, 3 calls,
> 1 denial, no action.

> **If every task CRASHes** with only `ExceptionGroup` in the result: either a
> `from __future__ import annotations` in your agent (the reference crashed on
> 50 of 50 tasks that way), or a TODO still raising `NotImplementedError`, which
> the task group wraps. Rerun one task without `2>/dev/null` to see which.

**3.3 — `C2`. The replay trap.** Read TODO 3's docstring and CONCEPTS
"Interrupt, checkpoint, resume, replay". Write three sentences in
`reports/lab22/graph_notes.md`: what happens on resume, what would go wrong if
`gate` also called the tool, and how your graph prevents it.

**3.4 — `C3`. Graph and loop, same sitting**, your pack, 5 runs each, local.
Then the loop once more: the same code, a second sitting.

```bash
R --agent graph --model $M --runs 5 --name ${P}_graph_local  | tee reports/lab22/graph_local.txt
R --agent loop  --model $M --runs 5 --name ${P}_loop_local   | tee reports/lab22/loop_local.txt
R --agent loop  --model $M --runs 5 --name ${P}_loop_local2  | tee reports/lab22/loop_local2.txt
```

Alone on the reference Mac, 3 runs on insurance took 61 s for the graph and
50 s for the loop. At 5 runs, allow about 5 minutes, or 15 on a slower laptop or
a longer pack. (The reference's 40–52 s a task came from a shared Ollama
queueing other jobs: do not plan from them.) With a key and time left, the graph
and the loop with `G=gemini/gemini-3.5-flash-lite`, `--model $G --rpm 8` (at
least 6¼ minutes each), saved as `_api`. The rest of the measurement hour is
for 3.5 and the verdict.

> **Checkpoint.** No crash, no exhausted budget; calls and tokens per task
> within about 15% of each other. Reference, insurance alone: 2.34 vs 2.42
> calls, 2,078 / 150 vs 2,241 / 145 tokens (rerun on a quiet machine, 3 runs:
> 2.37 vs 2.53, 2,125 / 171 vs 2,419 / 155). Insurance + finance: 2.82 vs 2.86
> calls, 3,766 / 257 vs 3,862 / 255 tokens; API 3.54 vs 3.64 calls.

**3.5 — Is it the same agent?** Per task, passes out of 5 for each; count the
tasks that moved up and down, graph against loop and loop against the second
loop. Lines of code, yours against `agent_loop.py`. One thing LangGraph gave
you, one it hid.

**What one pack and five runs can show.** That the graph works, gates what it
should, and costs what the loop costs; a gross break (a crash on every task, a
doubled action). Not a difference in success of the size the reference
measured (0.880 vs 0.836 on 50 tasks × 5 runs, p = 0.18). On 10 tasks a
two-sided sign test needs at least 6 tasks moving the same way, and none the
other, to reach p < 0.05. And the same loop code moved 0.860 → 0.836 between
two sittings: that is why the loop runs twice today.

> **Done when:** the gate transcripts, the replay note, three summaries from
> the same sitting (graph, loop, loop again), the per-task comparison, the lines
> of code.

---

# 4 · Part D — should an LLM make the decision? — 120 min

*Teammate 3, inside the container.*

```bash
D="python labs/lab22/decide/decide.py"
L=ollama/gemma4:e4b-mlx            # Windows / Linux: ollama/gemma4:e4b
$D sample
```

> **Checkpoint.** 300 claims, 100 rejected; the model at 0.017 on the sample,
> re-weighted: **₹553**/claim (whole holdout: ₹498, 6.6%). Then the first claim
> as the LLM sees it.

**4.1 — `D1`. Your three functions** (CODE_GUIDE §2–§4): `build_prompt`,
`parse_decision`, `hybrid_rule`. Then test the parser, before any model call,
on the replies its docstring lists: a fenced object, prose around an object, a
stray `}}`, `"Approve"`, `"3%"`, an empty string. Put the tests in
`labs/lab22/decide/test_parse.py` and run them with
`pytest -q labs/lab22/decide/test_parse.py` (a bare `pytest -q` also collects
other labs' tests).

**4.2 — `D2`. The first 90 claims, local:**

```bash
$D run --arm llm --model $L --subset 90 --run 1
```

Alone on the reference Mac, gemma4 takes about 0.6 s a decision: under a
minute for 90 (54 s). The 0.9–4.4 s in the reference's results was measured on
a shared GPU. Read twenty lines of output as they arrive: the decision, the
seconds, the reason.

**4.3 — The other 210, the repeat, the hybrid arm.** The same run number on the
full sample: `run` skips the claims it has already decided. Then run 2 on all
300 claims, and the hybrid arm, local:

```bash
$D run --arm llm --model $L --run 1
$D run --arm llm --model $L --run 2                      # the repeat, all 300 (about 3 min), for the flip rate
$D run --arm hybrid --model $L --run 1                   # the hybrid arm, local (about 3 min)
$D report | tee reports/lab22/decide_report.txt
```

Alone on the reference Mac, 300 claims took about 3 minutes. The rest of the
measurement hour is for 4.5 and the verdict.

> **Checkpoint.** Reference, gemma4 alone: ₹2,542 / ₹2,486 a claim on two runs
> (CIs 1,519–3,620 / 1,361–3,925), 26.3% / 27.3% automated, recall 0.80 / 0.81;
> 12.0% of decisions flip between runs. Review-all ₹500. The hybrid arm: the
> reference's gemma4 reviewed 300 of 300, both runs.

`report` prints the rupee table only for runs that decided **all 300** claims:
with run 2 on all 300 you get two rupee rows, and the flip rate over 300. If
your laptop cannot finish 300, report the flip rate on the claims both runs
decided and say the rupees are missing.

**4.4 — Optional, if the time allows.** The API: `$D run --arm llm --model
gemini/gemini-3.5-flash-lite --rpm 8 --subset 90` (about 11 minutes), then the
rest of the 300 (about 26 more). Thinking: `$D run --arm llm --model $L --think
--subset 90` (not timed alone; the reference's compute was 7.7–12 s a claim, so
allow 20 minutes).

**4.5 — `D3`. Read the reasons.** `report` lists the rejected claims your LLM
approved. Find one whose reason argues for rejection, or another pattern, and
write it down with the claim ID. Then the GUARDED row: what your `hybrid_rule`
did with the same decisions.

**What 300 claims can show.** That the LLM alone is far worse than
reviewing everything (the reference's never beat ₹500 in any resample), and how
often it changes its mind. Not bad claims paid on the holdout (a sample of 100
rejected claims cannot tell 0 bad approvals from 15), and not whether a veto
beats the model: even exact on all 3,796 claims, the reference's was −₹12.8 a
claim, interval −64.7 to +18.6.

> **Done when:** the parser tested, two full runs and the hybrid arm, the report
> saved, one failure named, the verdict paragraph for Aurora's head of claims.

---

# 5 · Part A, finished — score the fine-tune — 20 min

*Teammate 1, on the laptop, when the GGUF and the Modelfile are downloaded.*

**5.1 — Into Ollama.** The GGUF and the Modelfile in one folder (the hold-out
run's in a different one: both have the same file names):

```bash
cd ~/lab22_ft                         # wherever you put them
ollama create aip2-lab22-ft -f Modelfile
ollama list | grep aip2-lab22         # about 1.9 GB
```

**5.2 — `A3`. The same harness, the same way:**

```bash
cd $M1
PER_TICKET_OUT=$AIP2/reports/lab22/ft_tickets.json \
  .venv/bin/python $AIP2/labs/lab22/finetune/per_ticket.py \
  $AIP2/labs/lab14/harness.py --model ollama/aip2-lab22-ft --ctx 8192 \
  --extractor solutions.lab1_extract --save $AIP2/reports/lab22/ft.json
ollama stop aip2-lab22-ft
```

> **Checkpoint.** Reference: field **0.992**, record **0.942**, hi-en record
> 0.882, `needs_review` 0, schema valid 1.000; 105 s on the reference Mac alone
> (220 s shared). Your T4 fine-tune is QLoRA on a 4-bit base, not the Mac's
> bf16 LoRA: report what you get.

**5.3 — Is it real? Per ticket**, against the base:

```bash
python3 - $AIP2/reports/lab22/base_tickets.json $AIP2/reports/lab22/ft_tickets.json <<'EOF' | tee $AIP2/reports/lab22/paired.txt
import json, sys
from math import comb
a, b = ({r["id"]: r["metrics"]["field_accuracy"] for r in json.load(open(p))} for p in sys.argv[1:3])
up, down = sum(b[i] > a[i] for i in a), sum(b[i] < a[i] for i in a)
n = up + down
p = min(1.0, 2 * sum(comb(n, k) for k in range(min(up, down) + 1)) / 2 ** n) if n else 1.0
print(f"better on {up}, worse on {down}, same on {len(a) - n}; two-sided sign test p = {p:.2g}")
EOF
```

> **Checkpoint.** Reference: better on 95, worse on 0, p = 5e-29. A repeat run,
> if you have five minutes: the reference's was identical on 120 of 120.

**5.4 — Does it generalise?** The hold-out model, created as
`aip2-lab22-ft-holdout` from its own folder and scored the same way into
`ft_holdout.json` and `ft_holdout_tickets.json`. Then:

```bash
python3 $AIP2/labs/lab22/finetune/holdout_split.py $AIP2/reports/lab22/train_set_holdout/manifest.json \
    $AIP2/reports/lab22/base_tickets.json $AIP2/reports/lab22/ft_tickets.json \
    $AIP2/reports/lab22/ft_holdout_tickets.json | tee $AIP2/reports/lab22/holdout_split.txt
```

> **Checkpoint.** `held-out templates [1, 5, 9, 13, 17, 21, 25, 29]: 33 of 120
> test tickets`. Reference, unseen templates: ft-holdout field **0.777**, record
> 0.030; base (`qwen2.5:3b`) 0.769 / 0.030; urgency 0.182 vs 0.394. The number
> to compare is the hold-out model against the base **on the unseen tickets**,
> not against the headline.

**If the GGUF has not arrived by 2:15,** write the base row, the training
numbers you have and the reference's rows, labelled; score the fine-tune when
it arrives, before you tag. A missing row, explained, scores. An invented one
scores zero.

---

# 6 · The verdict — 15 min

All three, `reports/lab22/report.md`, one page: **which change would you keep,
and what is your evidence?**

- One row per change: the number on data the change never saw, its interval or
  its per-item count, what it cost, what your run was too small to show
- The change you keep, and the condition under which you would deploy it for a
  partner; the three you would not, each with the number against it
- One surprise, one negative result

---

# 7 · Show & tell — 10 min

Three teams, two minutes: the change you kept and the one number that decided it.

---

## Deliverables checklist

- [ ] `labs/lab22/`: `improve/improve.py`, `graph/graph_agent.py`,
      `decide/decide.py`, `decide/test_parse.py`
- [ ] `reports/lab22/`: `train_set/manifest.json`, `train_set_holdout/manifest.json`,
      `colab.md`, `base.json`, `ft.json`, `ft_holdout.json`, the three
      `*_tickets.json`, `paired.txt`, `holdout_split.txt`, `improve_*.json` and
      `.txt`, `graph_ask.txt`, `graph_deny.txt`, `graph_notes.md`,
      `graph_local.txt`, `loop_local.txt`, `loop_local2.txt`, `decide_report.txt`,
      `agent_log.md`,
      `report.md`, `CONTRIBUTIONS.md`
- [ ] The result files in `labs/lab22/graph/results/` and `labs/lab22/decide/results/`
- [ ] No `train.jsonl`, `valid.jsonl` or `.gguf` committed
- [ ] Tagged `lab22` and pushed

```bash
echo 'reports/lab22/train_set*/*.jsonl' >> .gitignore
git add .gitignore labs/lab22 reports/lab22 && git commit -m "lab22: make it better, and prove it" && git tag lab22 && git push --tags
```

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| Colab: no T4 offered, or the session disconnects | Free GPUs are not guaranteed. Try again; use the second account; keep the tab open. If no GPU all afternoon: the reference rows, labelled, and say so |
| Colab: the Unsloth install cell fails | Restart the runtime and run it again before changing anything else (the notebook's advice); record the versions it prints |
| Step 4: `chat template differs from Ollama's qwen2.5 template` | The training set was built with `--format chat`, or the tokenizer changed. Rebuild with the default `--format served`; if it still fails, tell us |
| `ollama create` from a safetensors folder: `unsupported MLX architecture: model "Qwen2ForCausalLM"` | Ollama 0.40's safetensors import is MLX-only and does not support Qwen2. Use the GGUF the notebook exports |
| `ollama create --quantize q4_K_M` on a GGUF: `create-time quantization is only supported for safetensors imports` | The notebook's GGUF is already Q4_K_M. Drop `--quantize` |
| The fine-tune scores like the base, or worse | Served through `ollama_chat/`, or the Modelfile's `TEMPLATE`/`SYSTEM` edited: the model sees a prompt it was not trained on. `ollama/` and the notebook's Modelfile, unchanged |
| `improve.py`: `TODO 1: the critique prompt -- write it first (CODE_GUIDE).` | As it says: CODE_GUIDE §5 |
| `improve.py`: a round prints `no candidate` | The optimiser's reply had no `<prompt>` block, or the call failed (`finish=` says which). One lost round, not a crash |
| `improve.py`: rounds take many minutes, or queue | Another client is holding Ollama: `ollama ps`. The reference's granite4 requests queued for over 10 minutes behind a busy gemma4 |
| `graph`: every task CRASH, `ExceptionGroup: unhandled errors in a TaskGroup` | Either `from __future__ import annotations` in `graph_agent.py` (`NameError: name 'Annotated' is not defined`, two groups deep: remove it), or a TODO still raising `NotImplementedError` inside the task group. Rerun one task without `2>/dev/null` to see which |
| `graph`: the same action twice in the ledger | A side effect in the node that calls `interrupt()`: it re-runs from the top on resume. Questions in `gate`, actions in `tools` |
| `graph`: old approvals leak into the next turn | `decisions` given a reducer; it must be replaced each turn, `messages` and `trace` appended |
| `decide.py`: `NotImplementedError: build_prompt -- CODE_GUIDE.md §2` | As it says: §2, then §3, §4 |
| `decide.py` with Gemini: slow, or `RateLimitError` | Free tier: `--rpm 8`. `call_llm` backs off on its own; a call that still fails is recorded as an error, never as a decision, and `run` retries it next time |
| `decide.py report`: your arm is missing from the table | It has not decided all 300 claims: run it again with the same `--run` (without `--subset`) |
| A local run's seconds are ten times the reference's | Another model loaded, or another teammate's job on the same Ollama. `ollama ps`; one measurement per laptop |

---

## The sentence to leave with

> **"Better" is a number on data the change never saw. Everything else is a
> demo.**
