# T11 — Beyond the Loop: Fine-Tuning, Decisions, Self-Improving Agents
**AI in Practice 2 · Theory 11 · 90 minutes · Week 8**

> **Prepares you for:** Lab 22 (make it better, and prove it), and the question
> every Immersion partner asks once the first version works: *can it be better?*
> **Assumes:** Labs 14–18. You have a local model you measured (Lab 14), an agent
> on a partner's tools (Lab 17) and a way to attack it (Lab 18). Today is about the
> four things people reach for next, and how to tell which one was worth it.

---

## Running order

| Min | Segment |
|---|---|
| 0–5 | Four ways to make it better |
| 5–30 | §1 Fine-tuning: when it is the answer, LoRA and QLoRA, a sovereign model on Colab |
| 30–50 | §2 Decisions: when a language model should decide; decision transformers |
| 50–68 | §3 Self-improving agents: reflection, memory, prompt optimisation, and Goodhart |
| 68–84 | §4 Frameworks and protocols: LangGraph, the rest, MCP and A2A |
| 84–90 | Lab 22 briefing |

Every number below is from this course's own reference runs.

---

## 0. Four ways to make it better

After Lab 17 your agent works. After Lab 14 your extractor works. Somebody now
asks for it to be better, and four answers are in fashion:

| Reach for | It changes | It costs |
|---|---|---|
| **Fine-tune** the model | the model's weights: format, style, a narrow skill | data, a GPU, a new artefact to version and serve |
| Let a model **decide** | who is accountable for the outcome | calibration, consistency, a harm you must price |
| Let the agent **improve itself** | its instructions, memory or examples | an evaluation it can overfit, a wider attack surface |
| Adopt a **framework** | how the loop is written and observed | a dependency whose decisions you did not read |

All four are *changes to a system that already has a measurement*. That is the
whole point of the last seven weeks: you can now say whether a change helped, on
data the change never saw. Most write-ups of these techniques cannot.

---

## 1. Fine-tuning: when it is the answer

### The ladder: climb it in order

1. **A better prompt** and a schema (Module 1, Lab 1).
2. **Retrieval** for knowledge the model lacks (Module 1, Labs 3–5).
3. **Examples** in the prompt (few-shot).
4. **Prompt optimisation** against a dev set (§3).
5. **Fine-tuning** for behaviour the prompt cannot reliably produce: a strict
   output format, a house style, a narrow task in a language the base model is
   weak in, or a *smaller* model that must do what a larger one does.
6. Pre-training: not your problem.

Fine-tuning is mostly for **behaviour, not knowledge**. A model fine-tuned on your
policy documents does not reliably "know" them; it learns to sound like them.
Knowledge that changes belongs in retrieval, where you can update it and cite it.

### LoRA in one picture

A weight matrix `W` (say 3,072 × 3,072) stays frozen. You learn a low-rank
update `ΔW = B·A`, with `A` of size r × 3,072 and `B` of size 3,072 × r, and use
`W + (α/r)·B·A`. At rank r = 16 that is 98,304 trainable numbers instead of
9,437,184: about 1% of the matrix. Applied to the attention and MLP projections
of every layer, a 3-billion-parameter model trains a few tens of millions of
parameters, and the adapter you keep is tens of megabytes.

**QLoRA** stores the frozen base in 4-bit (NF4) and keeps the adapters in 16-bit,
so a 3B model fits a free 16 GB Colab T4 with room for activations. It is the
same quantisation idea you measured in Lab 14, now used for training.

### Data: the part that decides the result

- **Disjoint from your test set.** Lab 22 generates training tickets from the
  Module 1 generator with a *different seed* and checks that none appears in the
  120-ticket test split you have used since Lab 14. A fine-tuned model scored on
  data it trained on proves nothing.
- **Quality over quantity.** A few hundred correct, consistent examples beat
  thousands of noisy ones. Your labels follow the annotation guide; so must the
  training labels.
- **The same prompt at training and at inference.** Change the system prompt
  after training and you are measuring a different model.

### Sovereign fine-tuning, and where the data goes

Colab is Google's computer. Lab 22 uploads *synthetic* tickets, which is fine. A
partner's real customer data may not leave the building (T8, Lab 15), and then
the training runs on the partner's hardware. Lab 22's reference run trained the
same model on a laptop to show that this is possible, and what it costs: 99
minutes on an Apple M4 Max for one epoch of 800 examples, about 7.6 GB of memory,
a 120 MB adapter (rank 16 on all seven projections of all 36 layers: 29.9
million trainable parameters).

### Serving what you trained

Merge the adapter into the base (or keep it separate), quantise to a GGUF file,
and serve it with Ollama exactly like any Lab 14 model. Then the Lab 14 harness,
unchanged, scores it. That last sentence is why the course built the harness
first.

**Measured (Lab 22, Part A)**, Qwen2.5-3B, the Lab 14 harness unchanged, 120 test
tickets:

| Model | field | record | Hinglish record |
|---|---|---|---|
| Qwen2.5-3B, prompted | 0.808 | 0.183 | 0.000 |
| **Qwen2.5-3B, fine-tuned** | **0.992** | **0.942** | **0.882** |
| Lab 14 best local (gemma4 e4b) | 0.923 | 0.567 | 0.471 |
| Lab 14 API (Gemini) | 0.930 | 0.625 | 0.471 |

Better on 95 tickets, worse on none; a repeat run identical. The weakest model in
the course became the strongest. **Then the test that matters:** a second adapter,
trained with 8 of the generator's 32 ticket templates held out, scored the 33 test
tickets from those templates at field 0.777 against the prompted base's 0.769 (`qwen2.5:3b`; no
gain), got urgency *worse* (0.182 vs 0.394), and invented a category (`emergency`)
that is not in the schema. It had learned the templates, not the annotation rules.

### What goes wrong

- **Better on the format, worse on the rest.** Fine-tuning narrows a model;
  check a task it was *not* trained on.
- **Overfitting to the generator.** Synthetic training data has the generator's
  habits. The test split shares them; a partner's real tickets will not. Lab 22
  measured exactly this: 0.992 on familiar phrasings, no gain on unfamiliar ones.
- **Licences.** Read the base model's licence for fine-tuned derivatives (T8 §2).
  Qwen2.5-3B is under the Qwen Research Licence (non-commercial), while the same
  family's 14B is Apache 2.0: the size decides.

---

## 2. Decisions: when should a language model decide?

### What a decision needs

A system that decides, rather than advises, needs three properties the course
has measured all term:

1. **Calibration:** when it says 70%, it is right 70% of the time (Lab 13).
2. **Consistency:** the same input gets the same decision (Lab 8: 240–300
   decisions flipped between builds of the supplied model).
3. **Cost awareness:** it acts on what an error costs, not on whether it is
   "accurate" (Lab 8: 197 : 1).

### The course's own evidence

- **Tabular decisions** belong to models trained for them. In Lab 22 Part D an LLM
  read the same 300 Aurora holdout claims as the Lab 11 model and decided approve or
  review (₹ per claim, re-weighted to the holdout; review-everything is ₹500):

  | Who decides | ₹/claim | automated | bad claims paid (of 100) | decisions that flip on a re-run |
  |---|---|---|---|---|
  | The Lab 11 model at its threshold | 553 on the sample, 497.6 on the holdout | 5–7% | 1 | 0 |
  | Gemini alone | 1,942–2,117 | 43–44% | 15–17 | 9.0% |
  | gemma4 alone (local) | 2,486–2,542 | 26–27% | 19–20 | 12.0% |
  | Gemini with the model's score and the rule | 541 on all 631 rejected claims | 7.2% | 5 of 631 | 6.7% |
  | **Guarded: the LLM may only veto the model's approvals** | **484.9** | 3.0% | 0 of 631 | |

  An LLM alone is ₹105–149 crore a year worse than reviewing everything. Given the
  score and the rule, Gemini still broke the rule (it approved claims scored up to
  0.117 and over ₹1 lakh), and 5 of its bad approvals came with a reason saying the
  claim should be rejected. Its stated probabilities used 11 distinct values and
  were over-confident at both ends (AUC 0.832, against the model's 0.915). The only
  defensible role measured: a veto that can stop an approval but never create one,
  and even that is not distinguishable from the model alone (−₹12.8 a claim,
  interval −64.7 to +18.6).
- **Rules that must never be broken** belong in code. The reference capstone
  slice decided eligibility in code and asked the model only to explain: 0
  ineligible referrals, where agents deciding for themselves made 8 and 19 in
  110 runs.
- **The model's place** is often to read what a rule cannot (free text, a
  scanned form) and to explain a decision a person makes.

### Reasoning ("thinking") models

Models that generate a long hidden reasoning before answering trade latency and
tokens for accuracy on multi-step problems. On a decision you must ask what the
thinking bought. Lab 22, gemma4 on 90 claims: no measurable gain in rupees (run 1
favoured thinking, run 2 reversed it), about 24 times the output tokens and 2–3
times the compute, more automation, and the highest re-run flip rate of any arm
(18.9%). In Lab 14
you also saw the failure mode: a thinking model that returned blank records for
nearly two hours while the harness reported no errors.

### Decision transformers: a different meaning of "decision model"

Reinforcement learning usually learns a policy by trial and reward. A **decision
transformer** (Chen et al., 2021) recasts it as sequence modelling: train a
transformer on logged trajectories of (return-to-go, state, action) tokens, then,
at run time, *ask for a high return* and let it generate the actions that
historically led there. It learns from logs (offline RL), needs no simulator,
and has been used for games, robotics and recommendation. It is not a chat model
deciding: it is a sequence model trained on decisions and their outcomes. Its
weakness is the same as any offline method: it cannot exceed what the logs
contain, and it inherits their biases. An insurer's logged decisions are a
trajectory dataset, with the subgroup gap of Lab 13 already inside them.

---

## 3. Self-improving agents

### The patterns

| Pattern | What improves | Example |
|---|---|---|
| **Reflection** | the next attempt, from a critique of the last | Reflexion (Shinn et al., 2023) |
| **Memory** | what it retrieves next time | episodic notes, skill libraries (Voyager) |
| **Prompt optimisation** | its own instructions or examples, against a metric | DSPy, OPRO, GEPA |
| **Self-training** | its weights, on its own successful outputs | STaR, distillation |

They share one loop: run, score, change something, keep the change if the score
went up. That loop is a hill-climber, and **its objective is your evaluation set.**

### Goodhart, measured

"When a measure becomes a target, it ceases to be a good measure." An agent that
rewrites its prompt to fix its dev-set failures will fix *those* failures. The
only evidence that it improved at the task is a set it never saw: the course's
test split and blind tasks exist for exactly this.

**Measured (Lab 22, Part B):** a loop that reads the extractor's dev-set failures and
appends up to six rules to Module 1's prompt, keeping a rule only if field accuracy
rises and record accuracy does not fall, five rounds:

| Extractor, optimised by | dev gain | test gain [95% CI] | test field |
|---|---|---|---|
| granite4 (weak), by qwen3.5:9b | +0.010 | **+0.030** [0.008, 0.052] | 0.805 → 0.835 |
| gemma4 (strong), by itself | +0.008 | +0.008 [−0.002, 0.020] | 0.922 → 0.930 |
| gemma4, a candidate that led on dev | +0.002 | **−0.006** | 0.922 → 0.916 |
| granite4, by DSPy's GEPA optimiser | +0.016 | **−0.017** [−0.037, 0.004] | 0.833 → 0.817 |

Three lessons, all measured. A weak model gained, and its test gain was no smaller
than its dev gain: the rules it learned restated the annotation guide. A strong
model's own "lessons" mostly made it worse: 18 of 20 candidates scored below round
0, and some contradicted the rules it had been shown. And Goodhart did appear, twice:
a candidate that won on dev by one field decision lost on test, and only the "record
must not fall" clause stopped it shipping; and DSPy's GEPA optimiser, with the same
models and budget, gained 0.016 on dev and lost 0.017 on test. (DSPy's prompt
format alone, before any optimisation, scored 0.833 on test against Module 1's
0.805: formatting moved the score more than any optimiser.) The loop's cost is the evaluation, not
the optimiser: about 630 extractor calls and 1.2 million tokens a run, against 5
optimiser calls; and every accepted rule makes every future call 10–22% longer.

### The other risk: an agent that edits itself

Lab 18 attacked agents through their tools. An agent that writes its own
instructions has made those instructions an input channel: a poisoned record that
reaches the critique can reach the next prompt. Keep the optimiser offline, review
the prompt it produces like any diff (Lab 10), and gate it in CI (Lab 12).

---

## 4. Frameworks and protocols

### LangGraph, and the rest

| Framework | What it is | Good at |
|---|---|---|
| **LangGraph** | the agent as a state graph: nodes, edges, shared state, checkpoints | human-in-the-loop interrupts, resumable runs, explicit control flow |
| LangChain | components: model wrappers, prompts, tool adapters | glue; most integrations exist |
| Langflow | a visual editor over LangChain | demos and prototypes |
| LlamaIndex | retrieval and document pipelines | RAG over many sources |
| CrewAI, AutoGen | several agents with roles talking to each other | multi-agent experiments |
| OpenAI Agents SDK, Google ADK | a vendor's loop with tracing | the vendor's models and tools |

Lab 17 built the loop by hand and on an SDK; Lab 22 rebuilds it in LangGraph on
the same MCP server and the same tasks. API model, five packs, five runs each:
LangGraph 0.880, the hand loop in the same sitting 0.836 (per task p = 0.18); local
model, two packs: 0.600 against 0.640. The same agent, within noise, in 103 lines
against the loop's 52. What LangGraph gave: a human-approval `interrupt()`, resumable
runs, an explicit graph. What it hid, measured: no step budget by default (a
recursion limit of 10,007), and a node with the interrupt and the tool call together
**re-ran on resume**, executing 3 planned calls as 6 and referring the same claim
twice. Choose a framework the way you chose a model in Lab 14: on
your tasks, measured, with its traces readable and its defaults read.

### Protocols: MCP and A2A

- **MCP** (Lab 16): how an agent reaches **tools and data**.
- **A2A** (Agent2Agent): how one agent delegates to **another agent** it does not
  control: discovery through an "agent card", tasks with states, streamed results.
  The trust questions of Lab 18 apply twice: the other agent's answers are
  untrusted input, and your actions on them still need a gate.

---

## 5. Lab 22 briefing

Four parts, one question: **which change would you keep, and what is your
evidence?** Start the Colab fine-tune first (it trains while you work), rebuild the
agent in LangGraph, run the self-improvement loop on dev and score it on test, let
an LLM decide Aurora's claims in rupees, and finish by scoring the fine-tuned model
with the Lab 14 harness. Bring a Google account for Colab.

---

## Reading

- Hu, E. et al. (2021), *LoRA*: §4 and Figure 1.
- Dettmers, T. et al. (2023), *QLoRA*: the NF4 and paged-optimiser sections.
- Chen, L. et al. (2021), *Decision Transformer*: §1–3.
- Shinn, N. et al. (2023), *Reflexion*; Khattab, O. et al. (2023), *DSPy*.
- LangGraph documentation: "human-in-the-loop" and "persistence".
- The A2A protocol specification: the agent card and task lifecycle.

## Check yourself

1. Your extractor misses Hinglish urgency. Name two rungs of the ladder to try
   before fine-tuning, and the measurement that would send you up to the next.
2. How many trainable parameters does a rank-8 LoRA add to one 4,096 × 4,096
   matrix? What fraction is that?
3. Why must the training tickets be generated with a different seed from the
   test split? What would a shared ticket do to your result?
4. Give two reasons an LLM should not decide Aurora's claims, each with a number
   from the course.
5. A self-improving prompt raises dev accuracy by 6 points and test accuracy by
   0. What happened, and what do you report?
6. What does LangGraph's interrupt give you that Lab 17's approval gate did not,
   and what does it hide?
7. How is a decision transformer trained, and why can it not do better than its
   logs?
