# Lab 22 Report — Make It Better, and Prove It

Team `AIP2-Labs_kk-rishabh`. Machine: Intel i5-1240P, 7.6 GiB in WSL2, CPU only (no GPU), Ollama 0.40.18.
**Parts B, C and D ran on `gemini/gemini-3.5-flash-lite`** (the local CPU would have needed hours);
Part A's base on local `qwen2.5:3b`, its fine-tune on Kaggle. Every run is smaller than the reference's.

## The change we would keep

We would keep **A, the fine-tune**. It is the only change that moved the number on data it never saw, and
by a lot: field 0.803 → **0.981**, record 0.217 → **0.875**, better on 88 of 120 test tickets and worse on
none (sign test p = 6.5e-27). We kept none of B, C or D.

| Change | Evidence on data the change never saw | Keep? |
|---|---|---|
| A. Fine-tune `qwen2.5:3b` | 120 test tickets, paired: field 0.803 → **0.981** (+0.178 [0.152, 0.205]), record 0.217 → **0.875**; hi-en 0.713 → 0.985 / 0.118 → 0.882; 88 better, 0 worse | **Yes** (only for templates it was trained on; see below) |
| B. Self-improving prompt | test field **−0.008 [−0.026, 0.009]**; Hinglish **−0.088 [−0.154, −0.029]**, 0 tickets better, 6 worse | **No**: it hurt Hinglish |
| C. LangGraph | graph 0.867 vs loop 0.833, and the *same loop* 0.900 in a second sitting; costs within 12% | **No need**: the same agent, more code |
| D. LLM decides claims | LLM alone ₹4,732–5,559/claim (CIs 3,378–7,508) vs review-all ₹500, model ₹553; 10.3% flip | **No** (veto-only at most) |

## A — the fine-tune (detail: colab.md, paired.txt)

QLoRA on Qwen2.5-3B-Instruct with 800 training tickets and 100 steps on a Kaggle T4 (25.4 min, peak 9.94 GiB).
Exported as a Q4_K_M GGUF (1.93 GB), loaded with `ollama create` from the notebook's unchanged Modelfile,
and scored with the unchanged Lab 14 harness (`per_ticket.py`), with the same flags as the base.

| | base `qwen2.5:3b` | fine-tuned | paired diff [95% CI] | better / worse |
|---|---|---|---|---|
| field, all 120 | 0.803 | **0.981** | +0.178 [+0.152, +0.205] | 88 / 0 |
| record, all | 0.217 | **0.875** | +0.658 [+0.575, +0.742] | 79 / 0 |
| field / record, en (103) | 0.818 / 0.233 | 0.981 / 0.874 | +0.163 / +0.641 | 73 / 0 |
| field / record, hi-en (17) | 0.713 / 0.118 | 0.985 / 0.882 | +0.272 / +0.765 | 15 / 0 |
| schema valid / needs_review | 120 / 3 | 120 / 0 | | |
| p50 / p95 latency (CPU) | 12.0 / 21.6 s | 11.8 / 16.4 s | | |

Per field: category 0.767 → 1.000, urgency 0.417 → 0.892, sentiment 0.542 → 0.975, escalate 0.833 → 0.983,
language 0.883 → 1.000. Urgency is the weakest field that remains. These are close to the reference's 0.808 → 0.992 and
0.183 → 0.942. Three of the base's 120 tickets were 60 s timeouts on our CPU, which count as misses. That
explains at most 3 of the 88 wins.

**Does it generalise? We did not run it.** We skipped the `--holdout-templates` second training run
for time. **The reference's row, labelled as such:** on templates the model never saw, field 0.777
vs base 0.769, record 0.030 vs 0.030, with urgency *worse* (0.182 vs 0.394). So our 0.981 most likely
shows that the model learnt *these templates*, not the task. The test tickets share templates with the
training set. On a new kind of ticket we would expect roughly base-level accuracy. We would deploy it only
with the schema check and `needs_review` kept in front of it.

**Sovereignty:** the training data went to Kaggle (Google). That is acceptable for synthetic tickets. A real insurer
would have to train on its own hardware (the 3B QLoRA fits in about 10 GiB of GPU memory). Inference is already fully local.

## B — the self-improving prompt (detail: improve_notes.md)

One of 5 rounds accepted (`--select dev`): dev +0.004, inside the measured round-0 noise floor of
0.006 (four scorings 0.929–0.935). On test it lost 0.008 overall and **0.088 on Hinglish**, an
interval that excludes zero. The second run (`--select split`) accepted nothing. Cost: 965
extractor + 10 optimiser calls, 1.9M input tokens, 2.6 min, ~$0.74; the prompt grew 157 → ~350 words
on every production call. A learned rule contradicts the guide: *"Never infer the product from
context … it must be explicitly named."*

## C — LangGraph (detail: graph_notes.md)

Gate: FN-04 with `ask`, one interrupt, resumed, one `record_match`, PASS (5 calls); with `deny`, one
denial, no action (7 calls). Finance, 3 runs each, one sitting, API:

| | Success | Calls/task | Tokens in/out | $/task |
|---|---:|---:|---:|---:|
| graph | 0.867 | 4.17 | 7,651 / 333 | 0.00313 |
| loop | 0.833 | 4.40 | 8,711 / 352 | 0.00349 |
| loop, again | 0.900 | 4.00 | 7,185 / 341 | 0.00301 |

Per task (passes of 3): graph vs loop differ on one task (FN-08 1 vs 0); loop vs loop-again on three
(FN-05 3→2, FN-07 1→2, FN-08 0→2). The loop moved more against itself than against the graph: same
agent. 0 crashes, 0 budgets exhausted. Lines: graph 102 vs our loop 95 (which also carries Lab 17's
verify pattern and Lab 18's defences). Gave: a pause that is data (checkpoint, `thread_id`,
`Command(resume=…)`). Hid: the gate node re-runs on resume (the replay trap), and the budget counts
super-steps, not calls.

## D — should an LLM decide? (detail: decide_notes.md)

The LLM alone automates 75% and lets 42 of 100 bad claims through: ₹5,559 and ₹4,732 a claim on two
runs, never below ₹500 in any resample. With the model's score it is still ₹4,364. Our veto-only rule
returns every arm to the model's ₹553. Failure read from the reasons: **CLM-1021302** approved with a
reason that says it "should be rejected" (no "reject" action, so "approve" read as "skip the assessor").

## What our runs were too small to show

A: generalisation to unseen templates (not run; reference row quoted), and a repeat scoring run.
C: 10 tasks × 3 runs cannot show a difference the size of the reference's (needs ≥ 6 tasks moving one
way). D: bad claims paid on the whole holdout; whether the veto beats the model. B: one seed per
selection mode; Gemini only, not the reference's granite4 + qwen3.5:9b.

**Surprise:** the loop scored 0.833 and 0.900 in two sittings of the same code: more than the graph
differed from it. **Negative result:** the self-improving loop's accepted prompt made Hinglish worse
on test (−0.088), while dev said it was better.
