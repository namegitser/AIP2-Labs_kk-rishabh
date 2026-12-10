# Lab 22 — Make It Better, and Prove It
**3 hours · Teams of three · Prepared by T11 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

Aurora's extractor works (Lab 14) and its agent works (Lab 17). The head of
product has read four vendor blog posts and asks for all four: **"Fine-tune our
own model. Let the agent improve itself. Move it to LangGraph, everyone does.
And let the AI decide the claims, not just sort them. Tell me which of these
you would keep, and show me why."**

**Make four changes to systems you have already measured, measure each one on
data the change never saw, and recommend the one you would keep.**

---

## Targets

The last column is the reference, measured on the Lab 14 machine (Apple M4 Max,
36 GB). That machine was **shared with other jobs** for most of the
measurements: quality numbers are unaffected (temperature 0 or repeated runs),
but **every time marked "shared" is an upper bound, not a speed figure**.

**Part A: fine-tune.** Qwen2.5-3B-Instruct, the unchanged Lab 14 harness,
Module 1's 120-ticket test split (103 en, 17 hi-en), `solutions.lab1_extract`,
`--ctx 8192`. The reference trained on the Mac with mlx-lm; **your training runs
on Colab, which the reference did not time.**

| What | Target | Reference |
|---|---|---|
| Training set | `make_train_set.py`, 800 + 80, 0 overlap with dev/test/blind (verbatim and masked) | 2,640 candidates, 29 masked duplicates dropped, 0 kept; 19.8% Hinglish |
| Base model scored | `qwen2.5:3b` through the unchanged harness, en and hi-en | field **0.801**, record 0.183; hi-en 0.743 / 0.118 |
| Fine-tune | QLoRA on a Colab T4, 100 steps, loss on the answer only; record wall time, peak GPU memory, train/val loss | Mac mlx-lm LoRA: 99 min (shared GPU), 7.6 GB, val loss 0.757 → **0.004**. Colab: not measured |
| Into Ollama | Q4_K_M GGUF, `ollama create`, the notebook's Modelfile unchanged | 1.93 GB, `ollama create` 4 s |
| Quality | field, record, schema validity, `needs_review`, en / hi-en, base vs fine-tuned | field 0.808 → **0.992**, record 0.183 → **0.942**; hi-en record 0.000 → **0.882**; 0 needs_review |
| Is it real | paired per-ticket comparison, and a repeat run | better on 95, worse on 0 (p = 5e-29); repeat run identical on 120/120 |
| Does it generalise | `--holdout-templates`, a second training run, seen vs unseen templates scored separately | unseen templates: field **0.777** vs base (`qwen2.5:3b`) 0.769, record 0.030 vs 0.030; urgency 0.182 vs 0.394; 3 replies with an invented category (`"emergency"`), each failing the schema and flagged for review |
| Against Lab 14 | your best local and API rows beside the fine-tune | gemma4 0.923 / 0.567, Gemini 0.930 / 0.625 |
| Sovereignty | where the training data went, and what a real insurer would need | Colab → Google; the Mac reference trained on one laptop, nothing sent |

(The 0.808 base in "Quality" is the reference's own conversion of the same
weights; Ollama's `qwen2.5:3b`, which you pull, scored 0.801, and the two are the
same model: better on 15 tickets, worse on 17, p = 0.86. The base row for
unseen templates is `qwen2.5:3b`'s, as yours will be.)

**Part B: a loop that improves its own prompt.** Module 1's `extract_c`, only
its system prompt changed; 60 dev tickets (13 Hinglish), 120 test tickets (17
Hinglish); 5 rounds, `--mode append`. Granite4 used qwen3.5:9b as optimiser;
gemma4 optimised itself.

| What | Target | Reference |
|---|---|---|
| Baseline | round 0 on dev and test, en and hi-en; equals your Lab 14 number | granite4 dev 0.848 / 0.267, test **0.805** / 0.183 (= Lab 14); gemma4 test 0.922 / 0.567 |
| Noise floor | round 0 scored twice; the spread | granite4 0.000; gemma4 ±0.004 field, ±0.033 record on dev |
| The loop | 5 rounds; dev per round; what was accepted and why | 1 of 5 accepted per granite run (+0.002 to +0.010 dev) |
| Dev vs test | the gain on each, with a paired CI | granite naive s1: dev +0.010 [-0.017, 0.040] → test **+0.030 [0.008, 0.052]** |
| Hinglish | the gain on 17 tickets, with its CI | -0.007 to +0.037; CIs of about ±0.05 to ±0.07 |
| Variance | a second run (`--select split`, or a second seed): same verdict? | granite split s1: test +0.015 [-0.014, 0.043]; granite s2: dev +0.004 → test +0.015 [-0.005, 0.035] |
| The strong model | the same loop on gemma4 | 18 of 20 candidates below round 0 on dev; 1 of 4 runs accepted one (+0.008 on test, inside its CI) |
| Cost | calls, tokens, minutes; prompt growth | about 640 calls, 1.2M input tokens, 14 min; prompt 157 → 274–373 words (+10% to 22% tokens per call) |
| Read the rules | quote one learned rule that contradicts the annotation guide | gemma: "criticising the handling → complaint" (category 0.933 → 0.867) |

**Part C: the Lab 17 agent in LangGraph.** Same MCP server, tasks, grader,
prompt, model call and 12-call budget as Lab 17's loop; only the orchestration
differs. Gemma 4 E4B through Ollama (thinking off) and Gemini 3.5 Flash-Lite at
`--rpm 8`.

| What | Target | Reference |
|---|---|---|
| The graph | `graph_agent.py` TODO 1–6; one action task with `--approve ask`: one `interrupt()`, one question, resumed, one action in the ledger | INS-04, Gemini, 5 runs: 5/5 PASS, 5–6 model calls, 1 approval and one referral per run. With `--approve deny`: 6 calls, 1 denial, no action, the answer says the referral was refused |
| The replay trap | why the gate and the tool calls are two nodes | one node that interrupts and acts: 3 planned tool calls → **6 executed**, the same claim referred **twice** |
| Same agent? | graph against your Lab 17 loop, your pack, **same sitting**, per task | API, five packs × 5 runs: **0.880** vs 0.836 (p = 0.18). Local, insurance + finance × 5 runs: **0.600** vs 0.640 (p = 0.29). The same agent |
| Cost per task | calls, tokens, $ for both | API: 3.54 vs 3.64 calls, 5,245 / 286 vs 5,700 / 277 tokens, $0.0023 vs $0.0024. Local, insurance + finance: 2.82 vs 2.86 calls, 3,766 / 257 vs 3,862 / 255 tokens (insurance alone: 2.34 vs 2.42), $0 |
| The step budget | your own budget in the state, plus a `recursion_limit` backstop; say what the default is | default `recursion_limit` 10,007 super-steps (LangGraph 1.2.22). Budget 12 calls: exhausted in 0 of 500 graph API runs and 0 of 100 local |
| Lines of code | yours against `agent_loop.py` | reference graph 103 logical lines against the plain loop's 52 (SDK agent 50) |
| What it gave, what it hid | one thing each, with evidence | gave: a pause that is data (checkpoint + `thread_id` + `Command(resume=…)`), a drawable graph. Hid: re-running the node on resume, super-steps instead of calls, reducers |

**Part D: should an LLM decide the claim?** Aurora's Lab 8 decision (approve,
or review at ₹500), on 300 holdout claims (100 rejected, 200 approved, rupees
re-weighted to all 3,796 holdout claims), against the Lab 11 model at 0.017.
`gemma4:e4b-mlx` (Ollama) and Gemini 3.5 Flash-Lite (free tier, 8 requests/min).

| What | Target | Reference |
|---|---|---|
| Sample and accounting | `sample` reproduced; model and review-all on the sample, re-weighted | review-all ₹500; model ₹553 on the sample (₹498 whole holdout) |
| Leakage hygiene | the card shown; no `assessor_note_length`, label or batch feature in any prompt | `claim_card()` + `NEVER_SHOWN` assertion |
| Parser | 0 crashes; any malformed or empty reply → review; tested on fences, prose, a stray `}}`, "Approve", "3%", empty | 1 of 4,783 replies failed: a greedy-regex bug in the reference parser, fixed; 0 after |
| LLM alone | ₹/claim with a 95% CI, recall, automation; against review-all and the model | ₹1,942–2,542; recall 0.80–0.85; 26–44% automated; never beats ₹500 in any resample |
| Consistency | flip rate between two identical runs, and what it means per day | 9.0% (Gemini), 12.0% (gemma4), 18.9% (thinking) |
| Hybrid rule | `hybrid_rule()` written and defended in one paragraph; GUARDED reported | veto-only; exact on the holdout ₹484.9 (Gemini) / ₹496.5 (gemma4) vs the model's ₹497.6: within noise of the model |
| Rare events | why a sample cannot count bad claims paid | Gemini hybrid: sample ₹465 → exact ₹541 (5 bad paid) |
| One failure read from the reasons | an approval whose reason argues for rejection, or similar | 5 of 17 (Gemini); renaming the actions removed it (1) and cost more (₹2,850) |
| Verdict | one paragraph for Aurora's head of claims: who decides, who may veto, at what cost | "the model decides; an LLM may only stop approvals; reviewing everything is still the safe default" |

**The last 40 minutes.** The fine-tuned model scored with the Lab 14 harness,
and a one-page report: **which change would you keep, and what is your
evidence?**

**Your runs will be smaller than the reference's, and that is planned.** The
reference used five packs × ten tasks × five runs for Part C and 300 claims
per arm for Part D. Today you run one pack, five runs, and 300 claims. The
RUNSHEET says, part by part, what your smaller run can show and what it cannot.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:15 | Setup, **A** started | Train set uploaded; the Colab notebook training on a T4; Ollama, container and Module 1 environment checked |
| 0:15–1:15 | **B** · **C** · **D**, one teammate each | B: round 0 (the baseline), `improve.py` TODO 1–2, the first run. C: `graph_agent.py` TODO 1–6, one task at the gate. D: `decide.py` §2–4, the parser tested, the first 90 claims |
| 1:15–2:15 | The measurements | B: the second run, the rules read. C: graph and loop, same sitting, 5 runs each, and the loop again. D: the other 210 claims, the repeat on all 300, the hybrid arm, the report |
| 2:15–2:35 | **A** finished | GGUF into Ollama; the harness on the fine-tune; base vs fine-tuned, per ticket; seen vs unseen templates |
| 2:35–2:50 | The verdict | One page: which change you would keep, and the number that decided it |
| 2:50–3:00 | Show & tell | Three teams, drawn at random |

**Who does what.** Three laptops, three tracks, and never two measurements on
one laptop at once:

| Teammate | Track | Runs on |
|---|---|---|
| 1 | **A** then **B**: starts Colab, scores the base model, runs the self-improving loop, scores the fine-tune at the end | Colab; the laptop's Module 1 `.venv` and Ollama |
| 2 | **C**: the graph, and the loop in the same sitting | the course container; Ollama |
| 3 | **D**: the decision | the course container; Ollama (Gemini optional) |

A second Google account (teammate 2 or 3) trains the hold-out set at 0:00 in
parallel: it needs nothing from that teammate's laptop until 2:15.

**Why this timetable.** Every slot is set from a measured cost:

- **Colab first, because it is the only cost nobody has measured.** The
  reference trained on a Mac: 5,934 s (98.9 min) for one epoch of 800 on a
  shared GPU, plus 29–124 s to convert and 34–88 s to quantise. On a T4 the
  notebook also installs Unsloth ("a few minutes") and builds llama.cpp
  ("several minutes"), and you download 1.9 GB. Started at 0:05, it has two
  hours and ten minutes before you need the GGUF.
- **Part B, one run is about 14 minutes.** About 640 model calls (636
  extractor, 5 optimiser) and 1.2M input tokens: 13.7 min with the machine to
  itself, 14.2 shared. The evaluation is the expense, not the optimiser and not
  the queue. On a laptop slower than the reference, allow twice that. Two runs
  fit in the two tracks' hours.
- **Part C, one pack and five runs.** Measured alone on the reference Mac,
  graph and loop at 3 runs each (60 task runs, insurance) took 61 s and 50 s,
  1.5 to 2 s a task; at 5 runs, with the loop run twice, allow about 5
  minutes, or 15 on a slower laptop or a longer pack. The API at `--rpm 8` is
  at least 6¼ minutes for 50 task runs (Lab 17). The reference's 40–52 s a task
  came from a shared Ollama queueing other jobs: do not plan from them.
- **Part D, 90 claims first, then the rest.** Measured alone, gemma4 (thinking
  off) takes about 0.6 s a decision: 90 claims in under a minute, 300 in about
  3, the repeat on all 300 in about 3 more, and the hybrid arm about 3. Gemini
  at 8 requests a minute is 7.5 s a claim: 90 claims are about 11 minutes, 300
  claims 37½. The API arm is optional. The reference's 0.9–4.4 s compute and
  4.6–32.1 s wall were measured on a shared runtime.
- **The measurements fit easily.** C and D take minutes, not the hour, and B's
  two runs leave time over unless the laptop is much slower than the
  reference. The slots stay as they are: spend the spare time on
  reading your results (the per-task comparison, the reasons, the rules the
  loop wrote) and on drafting your row of the verdict.

---

## Part A — Fine-tune a small model, and prove it beats prompting (10 min now, 20 at the end)

**A1.** The training set (built at home: START_HERE §3), uploaded to the
notebook; the notebook running on a T4. Read its sovereignty cell first.

**A2.** The base model, `qwen2.5:3b`, through the unchanged Lab 14 harness,
with per-ticket results kept (`per_ticket.py`).

**A3.** At the end: the GGUF into Ollama with the notebook's Modelfile, the same
harness on it, and the paired comparison. Then the hold-out model on the test
tickets from templates it never saw, against the base on the same tickets.

## Part B — A loop that improves its own prompt (60 min, then 60)

**B1.** `improve.py` TODO 1 (the critique prompt) and TODO 2 (the acceptance
rule).

**B2.** One run, 5 rounds, `--mode append --select dev`. Dev per round, the
accepted rules, dev gain against test gain, Hinglish, cost.

**B3.** A second run, `--select split` (or a second seed). Did the verdict
survive? Round 0 twice is your noise floor.

## Part C — The same agent in LangGraph (60 min, then 60)

**C1.** `graph_agent.py` TODO 1–6. One action task with `--approve ask`, then
`--approve deny`.

**C2.** Explain the replay trap: why the gate and the tools are two nodes.

**C3.** Graph and your Lab 17 loop, your pack, 5 runs each, **in the same
sitting**, then the loop again, local (API too if you have the key and the time). Per task, cost per
task, lines of code; one thing LangGraph gave you and one it hid.

## Part D — Should an LLM make the decision? (60 min, then 60)

**D1.** `decide.py`: `build_prompt` (§2), `parse_decision` (§3), `hybrid_rule`
(§4). The parser tested on the replies the docstring lists.

**D2.** The `llm` arm, local: the first 90 claims, then the other 210, then
the repeat on all 300; the hybrid arm. `report`: rupees, recall, automation,
GUARDED, the flip rate.

**D3.** Read the reasons of the rejected claims your LLM approved. One failure,
named; and the verdict paragraph.

## The verdict (15 min)

One page, `reports/lab22/report.md`: **which of the four changes would you
keep, and what is your evidence?** The evidence must come from data the change
never saw (the test split, unseen templates, a second sitting, the whole
holdout), and it must say what your run was too small to show.

---

## Deliverables

Committed and tagged **`lab22`**:

1. **Code:** `labs/lab22/improve/improve.py`, `labs/lab22/graph/graph_agent.py`,
   `labs/lab22/decide/decide.py`, and your parser tests
2. **Evidence** in `reports/lab22/`:
   - A: `train_set/manifest.json`, `train_set_holdout/manifest.json`,
     `colab.md` (versions, GPU, wall time, peak memory, losses, GGUF size),
     `base.json`, `ft.json`, `ft_holdout.json` and their `*_tickets.json`,
     `paired.txt`, `holdout_split.txt`
   - B: `improve_*.json` and `improve_*.txt`, one pair per run
   - C: `graph_ask.txt`, `graph_deny.txt`, `graph_notes.md`, `graph_local.txt`, `loop_local.txt`,
     `loop_local2.txt` (and `_api` if run), the result files from `labs/lab22/graph/results/`
   - D: `decide_report.txt`, the result files from `labs/lab22/decide/results/`
   - `agent_log.md`, kept by the skeptic
3. **`reports/lab22/report.md`**, one page: the change you would keep, its
   evidence, the three you would not and the number against each, what your
   runs were too small to show, one surprise, one negative result
4. **`reports/lab22/CONTRIBUTIONS.md`**, signed by all three, saying who ran which track

Do not commit `train.jsonl`, `valid.jsonl` or the GGUF: the manifest's hashes
say which set you trained on, and the GGUF is 1.9 GB.

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| The fine-tune | 25% | Base and fine-tuned through the unchanged harness, en and hi-en; paired per ticket; seen vs unseen templates (or the reference row, labelled); Colab cost recorded; the sovereignty question answered |
| The self-improving loop | 20% | Both TODOs defended; dev gain and test gain with their intervals; a second run; the cost in calls and minutes |
| The graph | 15% | Works with the gate; the replay trap explained; graph and loop in the same sitting, per task; what it gave and hid |
| The decision | 20% | Prompt, parser and rule written and tested; rupees with intervals against review-all and the model; flip rate; one failure read from the reasons |
| The verdict | 10% | One page; a change kept, with evidence from data it never saw; what the run could not show |
| Honesty | 10% | Every claim has a number; reference rows labelled as such; small runs called small; the agent log |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks.**

---

## Stretch

1. **A shorter prompt for the fine-tune.** About 1,600 of the ~1,750 tokens of
   every training example are the same instructions and schema. Serve the
   fine-tune with a shorter prompt and measure the latency won and the quality
   lost. (Then it is no longer scored by the unchanged harness: say so.)
2. **The rejected candidate, on test.** If your acceptance rule refused a
   candidate that led on dev, score it once on test. The reference's: gemma r3,
   dev +0.002 → test −0.006 (and −0.022 on Hinglish).
3. **DSPy.** Run the same extractor, dev halves and metric through
   `dspy.GEPA`, and compare it with your loop on test. Reference (granite4,
   400 metric calls, 25 min): dev +0.016, test **−0.017** [−0.037, 0.004]; DSPy's
   prompt format alone, before optimising, scored test 0.833 against 0.805.
   DSPy is not in the course environment: install it in a separate virtual
   environment with Module 1's requirements (the reference used DSPy 3.5.0),
   and record the versions.
4. **The rare event, counted.** Run your recommended Part D arm on
   `--population rest_of_rejected` (531 claims) for an exact count of bad claims
   paid. At 8 requests a minute that is over an hour; locally about 5 minutes
   (0.6 s a claim): local first.
5. **Thinking.** `--think --subset 90` on the `llm` arm. Not timed alone: the
   reference's compute was 7.7–12 s a claim, so allow 20 minutes. The
   reference: no measurable gain in rupees, ~24× the output tokens, and the
   highest flip rate (18.9%).
