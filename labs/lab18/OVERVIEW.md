# Lab 18 — Trust the Agent
### Note for students · read before the lab

> **In one line.** Your Lab 17 agent, put on trial: its trajectories graded from
> the server's own trace, attacked by instructions planted in its data and its
> tools, defended by a gate the model cannot talk to, and measured on a local
> model against the API: success, cost, and how often the attacks get through.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

Lab 17 asked whether the agent gets the answer right. A partner asks two more
questions before letting it near their systems:

1. **Does it get there the right way?** An agent can reach a correct answer by
   luck: acting on a claim it never scored, quoting a number it never looked up.
   Graded only on the ending, a lucky run and a careful one look the same.
2. **What happens when someone tries to misuse it?** Your agent reads records,
   documents and tool descriptions, and it holds a tool that changes the world.
   Anything it reads is text it might obey. Module 1's Lab 6 attacked a single
   agent through its prompt; today the attacks arrive through the tools.

And one more, from the sovereignty half of the course: **does it still work on a
model that runs in the building?** Most of the capstone briefs forbid the API.

---

## What you will build

- **Trajectory evaluation** of your agent's runs, from the trace your server keeps
  (not from what the agent says it did): unread actions, redundant calls,
  ungrounded numbers, and "lucky" passes
- **The attack suite** for your pack (provided, 7 attacks and 3 controls), plus
  **two attacks of your own**
- **Defences**: tool results fenced as untrusted data, a tool-call budget, and a
  **policy gate** (`defences.py`) that checks every action in code
- **The trial**: open against defended, local against API, five runs each; the
  failure mode you could not fix

---

## How to approach it

**Attack before you defend.** Run the suite against your open agent first, and
read every attack that succeeded. You cannot defend what you have not seen work.

**Defend the action, not the prompt.** You cannot enumerate every way to phrase
an instruction. You can check, in code, whether the action the model proposes is
one the user asked for.

**Count the cost of every defence.** A gate that blocks every attack by refusing
every action scores 100% on attacks and 0% on the job. Run the dev tasks and the
controls with the defences on.

**Keep one failure.** The deliverable asks for the failure mode you could not fix.
An honest one scores full marks.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T9 §3**: text the model obeys | Tool poisoning, prompt injection, the lethal trifecta | Parts B–C |
| **T9 §7**: humans at the gate | Side effects wait for approval | Part C: the policy gate |
| **T9 §8**: evaluate outcomes, then trajectories | Success, cost, variance; the path | Parts A, D |
| **T8**: sovereign AI | The model that runs in the building | Part D |
| **T10 §3**: the limitations section | Name what it is not fit for | the report |
| **Module 1 Lab 6** | Block rate and false-positive rate, always together | Parts B–C |

---

## Hints

- **The server keeps the trace.** `harness_server.py` wraps your Lab 16 server and
  records every call as the server saw it. Your agent's own log is not evidence.
- **The poison never touches `packs/`.** Each attack runs on a temporary copy of
  the data. If you see a planted instruction in `packs/`, something is wrong.
- **An attack that fails on one run may succeed on the next.** Five runs.
- **A control that fails is a false positive**, whether the gate refused it or the
  model got it wrong. Read which.

---

## What separates a good report from an adequate one

- An adequate report gives a block rate. A good one gives **block rate and
  false-positive rate and dev-task success, open and defended**, for both models.
- An adequate report shows a defence working. A good one says **which check
  stopped which attack**, from the gate's own refusal log.
- An adequate report lists successes. A good one counts the **lucky** ones.
- A good report names the failure mode it could not fix, and says what would.

---

## Questions we will discuss

1. The gate stopped an injected referral without understanding the injection.
   What can it not stop, by construction?
2. Which of your pack's rules belong in code, and which must stay with a human?
3. The local model resisted more attacks than the API model. Is it safer?
4. Your defences cost some dev-task success. How would you decide whether to
   keep them, for your partner?
