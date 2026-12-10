# Lab 22 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| The ladder: when fine-tuning is the answer | Part A | T11 §1 |
| LoRA and QLoRA, in numbers | Part A | T11 §1 |
| Train on what is served | Part A | T11 §1 |
| In-distribution is not generalisation | Part A | T11 §1 |
| Where the training data goes | Part A | T11 §1, T8 §1 |
| The hill-climber and its objective | Part B | T11 §3 |
| The acceptance rule | Part B | T11 §3 |
| Is it bigger than the noise? | Parts A–D | T8 §3, Lab 14 |
| A graph is a loop with names | Part C | T11 §4 |
| Interrupt, checkpoint, resume, replay | Part C | T11 §4 |
| What a decision needs | Part D | T11 §2 |
| Rupees, re-weighted | Part D | Lab 8 |
| Rare events are counted, not sampled | Part D | T11 §2 |
| A veto, not a vote | Part D | T11 §2 |
| Which change to keep | the verdict | T11 §0 |

---

## The ladder: when fine-tuning is the answer

Climb in order: a better prompt and a schema; retrieval for knowledge; examples
in the prompt; prompt optimisation against a dev set (Part B); then
fine-tuning, for **behaviour** the prompt cannot reliably produce: a strict
format, a house style, a narrow task in a language the base model is weak in,
or a small model that must do what a larger one does. Part A is the last case:
the prompted Qwen2.5-3B is the weakest extractor measured in the course (record
0.183, level with granite4).

A model fine-tuned on documents learns to sound like them, not to know them.
Knowledge that changes belongs in retrieval.

## LoRA and QLoRA, in numbers

A frozen weight matrix `W` and a learned low-rank update `ΔW = B·A`, used as
`W + (α/r)·B·A`. For one 3,072 × 3,072 matrix at rank r = 16, that is 98,304
trainable numbers instead of 9,437,184. Applied to all seven projections (q, k,
v, o, gate, up, down) of all 36 layers of Qwen2.5-3B: **29.9 M trainable
parameters (0.970%)**, a 120 MB adapter.

**QLoRA** keeps the frozen base in 4-bit NF4 and the adapters in 16-bit, so the
3B fits a free 16 GB T4. The notebook uses it (`load_in_4bit=True`). The Mac
reference trained the bf16 base with plain LoRA, so your model and the
reference's are not the same artefact: compare shapes, not decimals.

| Setting | Colab notebook | Mac reference |
|---|---|---|
| Base during training | 4-bit NF4 | bf16 |
| LoRA rank / alpha / dropout | 16 / 32 / 0.05 | 16 / scale 2.0 (= 32/16) / 0.05 |
| Batch | 2 × 4 accumulation = 8 | 1 × 8 accumulation = 8 |
| Steps | 100 (= 1 epoch of 800) | 100 |
| Learning rate | 2e-4, 10 warm-up steps, cosine | 2e-4, 10 warm-up steps, cosine to 2e-5 |
| Loss on | the assistant's JSON only | the same |

**The loss mask matters.** About 1,600 of the ~1,750 tokens of every example are
the same instructions and JSON Schema. Loss on the answer only means the model
is graded on the 45–74 answer tokens; without the mask, 97% of the gradient
would go to memorising the prompt. The reference learned the task in about 10
optimizer steps (train loss 0.095 at step 10).

## Train on what is served

The Lab 14 harness calls `ollama/<name>`. LiteLLM's `ollama/` route does not
send chat messages: it flattens them into one prompt,
`### System:\n{instructions + schema}\n\n### User:\nTicket:\n{ticket}\n\n`, and
posts it to `/api/generate`. Ollama then wraps that whole string as one **user**
turn under Qwen's **default** system line ("You are Qwen, created by Alibaba
Cloud…"). A training set written the textbook way (system = instructions, user
= ticket) would train on a layout the harness never serves: Lab 11's skew,
inside a prompt.

So `make_train_set.py` captures the request your extractor really sends and
renders it with LiteLLM's own template (`--format served`, the default), the
notebook checks the rendered text starts the way Ollama's will, and the
Modelfile's `TEMPLATE` and `SYSTEM` are copied from `qwen2.5:3b`. Base and
fine-tune then see byte-identical prompts. Keep it that way: the same prompt at
training and at serving, or you are measuring a different model.

## In-distribution is not generalisation

Module 1's generator writes every ticket from one of 32 body templates plus
noise. `make_train_set.py` uses a different seed and drops anything that
matches a dev, test or blind ticket verbatim or once names, numbers and e-mails
are masked (29 of 2,640 candidates). But **every training ticket still shares a
template with the test split**. The headline (0.992) is your queue's past
tickets scored on its future ones.

`--holdout-templates 1,5,9,13,17,21,25,29` leaves 8 templates out of training;
33 of the 120 test tickets come from them. The reference, on those 33:

| Model | unseen field | unseen record | unseen urgency | unseen category |
|---|---|---|---|---|
| base (the reference's own conversion) | 0.773 | 0.000 | 0.364 | 0.697 |
| `qwen2.5:3b` (the base you pull) | 0.769 | 0.030 | 0.394 | 0.667 |
| ft-holdout | **0.777** | **0.030** | **0.182** | **0.606** |

No gain; worse on urgency and category; and 3 schema failures the base never
had (`"category": "emergency"`, not in the enum: each retried, then flagged for
review, so `schema_valid` still reads 1.000). On the 87 tickets from seen
templates the same model gained +0.115 field and +0.414 record over the base
(the reference's own conversion).
**The gain is the templates, not the annotation rules.** One held-out split, one
run, 33 tickets, and half the data of the main fine-tune: the direction is the
finding, not the second decimal.

## Where the training data goes

Colab is Google's computer: what you upload is stored and processed on Google's
machines, under Google's terms. Synthetic tickets, fine. A partner's real
tickets, when the reason for going local (T8, Lab 15) was that the data must not
leave, no: making inference local is pointless if the training data has already
left. The alternative is on-premises training, and the reference shows it fits
one laptop: 99 minutes on an M4 Max for one epoch of 800, about 7.6 GB of
memory, nothing sent anywhere except the model download. A workstation with an
NVIDIA GPU runs the notebook's code without Colab.

**Licence.** `ollama show qwen2.5:3b --license` is the **Qwen Research
Licence**: non-commercial without a separate licence from Alibaba Cloud. Fine
for coursework. For a partner's commercial deployment the same recipe needs a
base whose licence allows it (granite4 and qwen2.5:14b were Apache 2.0 in Lab
14's check). Your own GGUF carries no licence text; the licence still binds.

## The hill-climber and its objective

Reflection, memory, prompt optimisation (DSPy, OPRO, GEPA): one loop. Run,
score, change something, keep the change if the score went up. Part B's:

```
score the prompt on dev            -> the field-level failures
show the optimiser: the annotation rules, the prompt, per-field accuracy, failing tickets
it proposes a revision             -> score that on dev
keep it only if accept() says so   -> repeat for N rounds
score round 0 and the best ONCE on test, with a paired interval
```

Its objective is your evaluation set. Whatever it fixes, it fixes on dev; the
only evidence that it improved at the *task* is a split it never saw. If the
dev gain is large and the test gain is zero, it learned dev (Goodhart). If the
test gain is as large as the dev gain, the rules it learned were general.

Two design choices the reference measured:

- **`--mode append`** (the default): Module 1's prompt stays fixed and the
  optimiser edits a list of at most 6 extra rules under it. **`--mode rewrite`**
  lets it rewrite the whole prompt: for gemma4, all 5 rewrites scored below
  round 0, because each one paraphrased away the decisive tests in the original
  (the claims/complaint boundary, the Ombudsman tense rule).
- **`--select dev`** shows failures from, and judges acceptance on, all 60 dev
  tickets. **`--select split`** shows failures from 30 and judges on the other
  30 (fixed, language-stratified), so the rule that keeps a change is not
  judged on the tickets that inspired it.

**What it costs.** About 630 extractor calls and 1.2M input tokens a run, 99% of
its tokens: the evaluation is the expense, not the optimiser. And the accepted
rules make the prompt 10% to 22% longer per call, a cost paid on every
production call.

## The acceptance rule

`accept(cand, best)` is the whole policy of the loop. The reference's: strictly
better field accuracy, **and record accuracy not worse**; ties rejected (a tie
changed nothing measurable, and accepting it lets the prompt grow for free). The
record clause earned its place: gemma4's round 3 led on dev by +0.002 (one field
decision); a field-only rule would have shipped it; on test it lost 0.006, and
0.022 on Hinglish.

No noise margin was used, and that is a measured weakness. Granite4 on its
runtime is deterministic at temperature 0 (round 0 identical in 6 runs); gemma4
on the MLX runner is not (round 0 of the same prompt: 0.940–0.944 field,
0.650–0.683 record on dev), so with gemma4 a candidate can be accepted on noise.
On 60 tickets and 8 graded fields, one field on one ticket is 1/480 ≈ 0.002 of
field accuracy.

## Is it bigger than the noise?

The same tools as Lab 14, used four ways today:

- **Per item, paired.** Both arms saw the same tickets, tasks or claims: count
  the items where B beat A and where A beat B, ignore ties, and apply a
  two-sided sign test. 95 to 0 (the fine-tune) is not noise. 7 to 2 (graph vs
  loop, API, p = 0.18) is.
- **A paired bootstrap interval.** `improve.py` resamples the per-ticket
  difference (2,000 times) and reports a 95% interval. If it crosses zero, the
  gain is not established.
- **Run to run.** Score the unchanged baseline again. The spread between the two
  is your noise floor: 0.000 for granite4, ±0.004 field for gemma4 on dev.
- **Sitting to sitting.** The same Lab 17 loop code, model and tasks: 0.860 in
  September, 0.836 in November, one task 5/5 → 1/5. Compare a new framework
  with the old loop run **in the same sitting**, never with an old number.

Small samples: 17 Hinglish test tickets give intervals of about ±0.05 to ±0.07
on a gain. Say what you cannot conclude.

## A graph is a loop with names

```
START -> agent --(no tool call)----------------> END
           |  --(tool calls, all read-only)-----> tools --> agent   (or END: budget spent)
           |  --(a call needs a human)----------> gate --> tools
```

- **State** is a typed dict that flows through the graph. Each node returns
  only the keys it changes. A key with a reducer (`operator.add`) is
  **appended** to; a key without one is **replaced**. `messages` and `trace`
  append; `decisions` must be replaced each turn, or old approvals leak into the
  next one.
- **Edges** are either fixed (`gate -> tools`) or conditional: a routing
  function reads the state and names the next node.
- **The step budget is yours.** `recursion_limit` counts super-steps (node runs),
  not model calls, and its default in LangGraph 1.2.22 is **10,007**, not the 25
  most tutorials still quote: by default there is no budget. Keep Lab 17's 12
  model calls in the state and route to END on it; set `recursion_limit` a
  little above what 12 calls can need, as a backstop.

The graph is about twice the code of the loop it replaces (103 logical lines
against 52) for the same behaviour. What the extra lines buy is the next section,
and a picture: `graph.get_graph().draw_mermaid()`.

## Interrupt, checkpoint, resume, replay

`interrupt(value)` inside a node pauses the whole graph; the run's state goes
into the **checkpointer** under a `thread_id`; `ainvoke` returns the state with
an `__interrupt__` key (not an exception) whose value is your question.
`ainvoke(Command(resume=answer), config)` continues it. Without a checkpointer
there is nothing to pause into. With a persistent one, the human could answer
tomorrow, from another process; `InMemorySaver` dies with the process. Lab 17's
gate was a blocking function call.

**The trap: on resume, LangGraph re-runs the interrupted node from the top**,
replaying the answers already given, in order. Anything with a side effect
before the `interrupt()` happens again. Measured on the course server: one node
that looped "call the tool; if gated, interrupt first" over 3 calls, both
approvals yes, executed **6** tool calls and referred the same claim **twice**.
Hence two nodes: `gate` asks the questions and is safe to replay; `tools` acts.

## What a decision needs

A system that decides, rather than advises, needs **calibration** (when it says
70% it is right 70% of the time), **consistency** (the same input, the same
decision) and **cost awareness** (it acts on what an error costs). The Lab 11
model has all three by construction: a probability, a fixed bundle, a threshold
chosen in rupees. An LLM has to be given the costs in words, and the reference
measured how far that got:

| | Lab 11 model | Gemini | gemma4 |
|---|---|---|---|
| ₹/claim alone | 553 on the sample, 497.6 on the holdout | 2,117 / 1,942 | 2,542 / 2,486 |
| decisions that flip on a re-run | 0 | 9.0% | 12.0% |
| stated P(reject): AUC · distinct values | 0.915 · 300 | 0.832 · 11 | 0.599 · 22 |

At 2,000 claims a day, a 9–12% flip rate is 180–240 customers a day whose
outcome depends on which call they happened to get.

## Rupees, re-weighted

Lab 8's cost function, unchanged: approve a claim that should have been
rejected and Aurora pays its amount; review it and an assessor costs ₹500.
The sample is stratified (100 rejected, 200 approved) so rejected claims are
present at all, which makes each sampled rejected claim stand for 6.31 holdout
claims and each approved one for 15.82. `report` re-weights, so rupees describe
all 3,796 holdout claims and compare directly with the model's ₹498.

One consequence: one bad claim in the sample (weight 6.31, ₹1 lakh) moves the
model's own number from ₹498 to ₹553. Compare arms on the **same claims**,
paired, and quote the model on the whole holdout.

## Rare events are counted, not sampled

A bad claim paid is rare. 0 of 100 sampled rejected claims approved is
consistent with up to ~3% of all rejected claims, about 19 of 631. The
reference's Gemini hybrid looked like the winner on the sample (₹465, cheaper
than reviewing everything in 100% of resamples, 0 of 100 approved); deciding all
631 rejected claims, it paid 5 bad ones and cost ₹541, worse than reviewing
everything. A bootstrap resamples what it has; it cannot invent the failures it
never drew. `--population rest_of_rejected` counts them exactly.

## A veto, not a vote

`hybrid_rule(p_model, llm_decision)` decides who may do what when both have a
say. The options:

- the LLM may **approve** what the model sends to review (a vote that creates
  automation: the measured failures were over-confident approvals);
- the LLM may **stop** what the model would approve, never create an approval
  (a veto);
- the LLM decides, the model is ignored (the `llm` arm).

The reference's GUARDED rule is the veto: approve only if the model approves
*and* the LLM agrees. Exact on all 3,796 holdout claims: ₹484.9 with Gemini,
₹496.5 with gemma4, against the model's ₹497.6. Paired against the model:
−₹12.8 a claim, interval −64.7 to +18.6: **not distinguishable from the model**,
resting on two bad claims. Rules that must never be broken belong in code; the
model's place is often to read what a rule cannot and to explain a decision a
person makes.

## Which change to keep

All four are changes to a system that already has a measurement. Keep a change
when, on data it never saw, it is better by more than the noise, at a cost you
can name, with a failure mode you have seen. The reference's four, in one line
each:

| Change | On data it never saw | Cost | Failure seen |
|---|---|---|---|
| Fine-tune | unseen templates: 0.777 vs base (`qwen2.5:3b`) 0.769 | a GPU, a new artefact, a licence | invents `emergency` |
| Self-improving prompt | granite4 test +0.030 [0.008, 0.052]; gemma4 mostly worse | ~630 calls a run; a longer prompt forever | rules that contradict the guide |
| LangGraph | 0.880 vs 0.836 same sitting, p = 0.18 | twice the code, a dependency | replay on resume acts twice |
| LLM decides | ₹1,942–2,542 vs ₹500 | an API call a claim | approves claims its reason rejects |
