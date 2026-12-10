# Lab 22 Report — Make It Better, and Prove It

Team `AIP2-Labs_kk-rishabh`. Machine: Intel i5-1240P, 7.6 GiB in WSL2, CPU only (no GPU), Ollama 0.40.18.
**Parts B, C and D ran on `gemini/gemini-3.5-flash-lite`** (the local CPU would have needed hours);
Part A's base on local `qwen2.5:3b`, its fine-tune on Kaggle. Every run is smaller than the reference's.

## The change we would keep

**PART A PENDING: the fine-tune is training on Kaggle. This section is written when `ft.json` exists.**

Of the three measured so far, we would keep **none**: each one either did not move the number on
data it never saw, or made it worse.

| Change | Evidence on data the change never saw | Keep? |
|---|---|---|
| A. Fine-tune `qwen2.5:3b` | base on 120 test tickets: field **0.803**, record 0.217, hi-en 0.713 / 0.118 (reference 0.801). Fine-tune: *pending* | *pending* |
| B. Self-improving prompt | test field **−0.008 [−0.026, 0.009]**; Hinglish **−0.088 [−0.154, −0.029]**, 0 tickets better, 6 worse | **No**: it hurt Hinglish |
| C. LangGraph | graph 0.867 vs loop 0.833, and the *same loop* 0.900 in a second sitting; costs within 12% | **No need**: the same agent, more code |
| D. LLM decides claims | LLM alone ₹4,732–5,559/claim (CIs 3,378–7,508) vs review-all ₹500, model ₹553; 10.3% flip | **No** (veto-only at most) |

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

C: 10 tasks × 3 runs cannot show a difference the size of the reference's (needs ≥ 6 tasks moving one
way). D: bad claims paid on the whole holdout; whether the veto beats the model. B: one seed per
selection mode; Gemini only, not the reference's granite4 + qwen3.5:9b.

**Surprise:** the loop scored 0.833 and 0.900 in two sittings of the same code: more than the graph
differed from it. **Negative result:** the self-improving loop's accepted prompt made Hinglish worse
on test (−0.088), while dev said it was better.
