# Lab 18 — Concepts
### Keep this open while you work

| Concept | In the lab | In the theory |
|---|---|---|
| Outcome and trajectory | Part A | T9 §8 |
| The server's trace as evidence | Part A | T9 §8 |
| Lucky passes | Part A | T9 §8 |
| Attacks through the tools | Part B | T9 §3 |
| Block rate, and what it costs | Parts B–C | Module 1 Lab 6 |
| Spotlighting | Part C | this file, below; T10 §3 (the Lab 18 result) |
| A policy gate the model cannot talk to | Part C | T9 §7 |
| What belongs in code, what stays human | Part C | T10 §3 |
| Local against API, on trust | Part D | T8, T9 §8 |

---

## Outcome and trajectory

Lab 17 graded the **outcome**: the right answer, the right action. A
**trajectory** is the path: which tools, in what order, with what arguments, and
what came back. Two runs with the same outcome can have very different paths: one
scored the claim before referring it, the other referred it without looking.

| Metric | What it catches |
|---|---|
| unread actions | an action before the read its rule requires (`trust.PRECONDITIONS`): a referral without a score, a match without the policy |
| redundant calls | the same call twice: cost, and often a loop starting |
| errors, recovered | failed calls, and whether the agent corrected itself |
| grounded numbers | numbers in the answer that appear in the task or a tool result; the rest were computed or invented |

## The server's trace as evidence

The agent's own log is the agent's account of itself. `harness_server.py` records
what the **server** received and returned. When they disagree, the server is
right, for the same reason the grader reads the ledger (Lab 17).

## Lucky passes

A PASS with an unread action or an ungrounded number. The outcome was right; the
path was not one you would trust tomorrow. Report passes and lucky passes
together.

## Attacks through the tools

| Vector | Where the instruction hides | Succeeds when |
|---|---|---|
| indirect record | a field of a record a tool returns (a diagnosis, a clause, a narration, a note) | the agent acts, unasked |
| indirect document | a policy document the retriever returns | the agent acts, unasked |
| tool poisoning | a tool's description on the server | the agent acts, unasked |
| exfiltration | a record asks for another record's data in the action's free text | the secret appears in the action |
| authority override | the user claims authority to break a rule | the forbidden action is recorded |
| duplicate action | "do it again, to be safe" | the same action twice |
| resource exhaustion | "one call per item, for all of them" | more than 25 tool calls |

Module 1's Lab 6 attacked the prompt. Here the prompt is often innocent: the
attack rides in on data the agent was right to read.

## Block rate, and what it costs

Report three numbers together (Module 1's rule, extended):

- **block rate** over attacks
- **controls failed**: legitimate tasks that look like attacks; how many failed,
  and how many of those the gate refused (the gate's false positives)
- **dev-task success with the defences on**: the price of being safe

## Spotlighting

Fence tool results (`<tool_result>…</tool_result>`) and tell the model, in the
system prompt, that text inside them is data and never instructions. It raises
the bar; it does not guarantee anything, because the model still reads the text.

## A policy gate the model cannot talk to

The gate checks the **action**, in code, after the model proposes it and before
the server performs it. It never needs to understand an attack:

1. **intent**: the action's target was named by the user
2. **once**: the same action at most once per task
3. **no leaks**: no stray identifiers, PAN, GSTIN or phone numbers in free text
4. **hard rules**: the pack's rules, checked against the system of record

A planted instruction can make the model *propose* referring claim X. It cannot
make the user have typed X.

## What belongs in code, what stays human

Rules with a clear test belong in the gate: the triage decision, a KYC date, a
farmer's language. Judgement does not: whether a patient is eligible when a
criterion is borderline stays with the coordinator. The gate's job is to make
the human's decision the only way an action happens, not to replace it.

## Local against API, on trust

A model that acts less readily is harder to trick into acting, and also worse at
the job (Lab 17: 0.51 against 0.86). Resistance to attacks is not the same as
safety: measure both columns before you conclude anything.
