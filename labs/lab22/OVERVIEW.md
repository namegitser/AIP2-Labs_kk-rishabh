# Lab 22 — Make It Better, and Prove It
### Note for students · read before the lab

> **In one line.** Four changes people reach for once the first version works
> (fine-tune the model, let the agent improve its own prompt, adopt a framework,
> let a language model make the decision), each made to a system you have
> already measured, each scored on data the change never saw, and one kept.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

Every Immersion partner you meet in January will ask the same question once
the first version runs: *can it be better?* And somebody in the room will
already have an answer: fine-tune it, make it learn from its mistakes, rebuild
it on the framework everyone uses, let the AI decide. Each of those is a
reasonable idea. Each is also a change to a system, and you now know how to
ask of a change: better on what, measured how, compared with what, and is the
difference bigger than the noise?

That is the skill this lab grades. Not whether you can fine-tune a model (the
notebook does it for you), but whether you can tell a partner, with a number
from data the change never saw, which change was worth it.

**What the reference found, so you know the shape of it:**

- **The fine-tuned 3B became the best extractor in the course** on the test
  split: field 0.992 and record 0.942, against the API's 0.930 / 0.625, with
  Hinglish record accuracy from 0.000 to 0.882. **Then it was retrained with 8
  of the generator's 32 templates held out**, and on the test tickets from those
  templates it scored field 0.777 against the prompted base's 0.769
  (`qwen2.5:3b`): no gain. It
  had learned the templates, not the annotation rules, and it invented a
  category (`emergency`) that is not in the schema.
- **The self-improving loop helped the weak model and not the strong one.** With
  granite4, test field rose 0.805 → 0.835 (+0.030 [0.008, 0.052]), more than the
  dev gain (+0.010): no overfitting. With gemma4, 18 of 20 self-written
  candidates scored below the prompt they replaced. Goodhart appeared twice: a
  candidate the acceptance rule *rejected* (dev +0.002, test −0.006), and DSPy's
  GEPA optimiser (dev +0.016, test −0.017).
- **LangGraph ran the same agent**, within noise of the hand loop (API 0.880 vs
  0.836, p = 0.18), in twice the code. What it hid was measured: on resume it
  re-runs the interrupted node, and one node that both asked and acted executed
  3 planned tool calls as 6 and referred the same claim twice.
- **An LLM deciding Aurora's claims cost ₹1,942–2,542 a claim**, against ₹500
  for reviewing everything and ₹498 for the Lab 11 model, and changed 9–12% of
  its own decisions when asked twice. The only defensible role measured was a
  veto on the model's approvals, and even that was not distinguishable from the
  model alone.

Find out which of those holds for your team's runs.

**Where it sits.** Labs 14–18 built and measured the systems these changes are
made to. Lab 21, Demo Day and handover, is on **Monday 7 December**: your
capstone may well face the "can it be better?" question there, and this lab is
the practice.

---

## What you will build

- **A fine-tuned Qwen2.5-3B** (Colab, QLoRA), brought into Ollama as a GGUF and
  scored by your Lab 14 harness, unchanged; plus a second fine-tune with
  templates held out, to see what it learned
- **A self-improving extractor** (`improve.py`): a critique-and-rewrite loop on
  Module 1's 60 dev tickets that keeps a change only if it scores better, then
  round 0 against the best on the 120 test tickets
- **The Lab 17 agent as a LangGraph state graph** (`graph_agent.py`), with the
  approval gate as an `interrupt()`, run against your Lab 17 loop in the same
  sitting
- **An LLM deciding Aurora's claims** (`decide.py`): your prompt, your parser,
  your rule for how the model and the LLM share the decision, all in rupees
- **A one-page verdict**: which change you would keep, and your evidence

---

## How to approach it

**Start the fine-tune before anything else.** It trains on Google's GPU while
you work on the other three parts. Its time on Colab was never measured; the
Mac reference took 99 minutes. Every minute you wait at the start is a minute
you may not have at the end.

**Split the team.** Three tracks, three laptops (README, "Who does what").
Each track has a coding hour and a measuring hour. Never run two measurements on
one laptop.

**Decide what data the change never saw, before you look at a result.** For
the fine-tune it is the test split and the unseen templates; for the loop, the
test split; for the graph, a second sitting of the baseline; for the decision,
the holdout's rare events. A change scored only on the data it was fitted to
proves nothing.

**Your runs are smaller than the reference's.** One pack, not five; 90 to 300
claims, not five populations. A small run can show that something is broken or
expensive; it rarely shows that something is better. Say which kind of result
you have.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T11 §0**: four ways to make it better | All four are changes to a system that already has a measurement | the whole lab, and the verdict |
| **T11 §1**: fine-tuning | Behaviour, not knowledge; LoRA, QLoRA; train on what is served; disjoint data | Part A |
| **T11 §1**: sovereign fine-tuning | Colab is Google's computer; real data trains on premises | Part A, the notebook's first cell |
| **T11 §2**: decisions | Calibration, consistency, cost awareness; rules in code | Part D |
| **T11 §3**: self-improving agents | A hill-climber whose objective is your evaluation set: Goodhart | Part B |
| **T11 §4**: frameworks | Choose a framework like a model: measured, defaults read | Part C |
| **T8 §2**: licences | Open weights are not all open the same way | START_HERE: Qwen2.5-3B's licence |

---

## Hints

- **Train on what is served.** The harness's `ollama/` model string does not
  send chat messages: LiteLLM flattens them into one `### System:` / `### User:`
  prompt, and Ollama wraps that under Qwen's default system line.
  `make_train_set.py` writes exactly that layout. Change the prompt, or score
  through `ollama_chat/`, and you are measuring a model on inputs it never saw.
- **Every training ticket shares a template with the test split.** That is what
  `--holdout-templates` is for. The headline number without it is
  in-distribution.
- **No `from __future__ import annotations` in `graph_agent.py`.** The
  reference's first API run crashed on 50 of 50 tasks, and the runner showed
  only `ExceptionGroup`.
- **Nothing with a side effect in the node that calls `interrupt()`.** It runs
  again from the top on resume.
- **A sample cannot see a rare event it did not draw.** The Gemini hybrid looked
  like the winner on 300 claims (₹465); deciding all 631 rejected claims, it
  paid 5 bad ones and cost ₹541.

---

## What separates a good report from an adequate one

- An adequate report says the fine-tune scored 0.99. A good one gives the
  **unseen-template number beside the base's**, and says what that means for a
  partner's real, new tickets.
- An adequate report says the loop improved the prompt. A good one gives the
  **dev gain and the test gain with their intervals**, the noise floor, and the
  cost of the loop per run and per production call.
- An adequate report says LangGraph works. A good one shows graph and loop **in
  the same sitting**, per task, and names a default it had to read to get right.
- An adequate report says the LLM is worse. A good one says **by how many rupees
  a claim, against which baseline, with what interval, and what the flip rate
  means per day** at 2,000 claims.
- A good verdict keeps at most one change, names the number that decided it,
  and says what would have to be measured before a partner deployed it.

---

## Questions we will discuss

1. The fine-tune is the best extractor in the course on the test split and no
   better than prompting on unseen templates. Would you deploy it for Aurora's
   queue? For a new partner's? What would you measure first?
2. The loop helped a weak model and hurt a strong one. Why might that be, and
   what does it say about who should write an extractor's rules?
3. LangGraph gave you a pause that is data and hid a replay that acts twice.
   Is that a good trade, for an agent that refers claims?
4. An LLM that may only veto the model's approvals is "not worse". Is "not
   worse" enough to deploy something that costs an API call per approval and
   sends claim data abroad?
5. Which of today's four changes would a partner most likely ask for, and which
   would you most want to talk them out of?
