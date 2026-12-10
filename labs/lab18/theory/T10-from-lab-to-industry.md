# T10 — From Lab to Industry
**AI in Practice 2 · Theory 10 · 90 minutes · Week 6**

> **Prepares you for:** Lab 18 (trust the agent), Lab 19 (capstone kickoff) and
> the Immersion Project in January.
> **Assumes:** Labs 8–17. Today is about everything around the system: the client
> who asks for it, the data you may not move, the people it can hurt, and the team
> who inherits it.

---

## Running order

| Min | Segment |
|---|---|
| 0–25 | §1 Scoping: from a vague ask to a signed page |
| 25–45 | §2 Working under an NDA: what may leave, what may go in a prompt |
| 45–65 | §3 Responsible deployment: who is harmed, and the limitations section |
| 65–80 | §4 The handover: runbook, decision records, on-call notes |
| 80–88 | §5 What partners will expect in January, plainly |
| 88–90 | Labs 18–19 briefing |

Every example is from this course's own reference runs (the "Reference" columns of the lab READMEs),
because an example you measured yourself is the only kind a partner believes.

---

## 1. Scoping: from a vague ask to a signed page

A partner's first sentence names an outcome: "automate our reconciliation",
"find the eligible patients", "tell us what to worry about in these contracts".
It is rarely the requirement. The requirement is in what they did not think to
say: which error is unacceptable, who is accountable, what must never happen,
what the auditor will ask for.

Scoping turns the ask into five things, in this order:

1. **The decision** the system supports, and **who makes it**. A coordinator
   refers a patient; a clerk records a match; a lawyer decides what to escalate.
   Most systems in this course support a decision; none should make it alone.
2. **The users**, how often they decide, and what they need in front of them.
3. **The metrics**, each tied to a harm, with a measured baseline and a target.
4. **"Done"**, written as tests someone outside the team can run.
5. **Scope**: what is in, what is out, and what the system must never do.

**Ask about harm before accuracy.** "How accurate must it be?" produces a
number with no meaning. "What happens when it is wrong, and to whom?" produces
the metric. In the capstone's Brief 2 the answer is "an ineligible patient is
referred": the target becomes zero ineligible referrals, and recall of eligible
patients becomes the secondary metric. That one question reverses what a team
would otherwise optimise.

**Metrics a client can sign** have four parts: the harm, the baseline you
measured, the target, and how it is measured (the set, the check, the number of
runs). Every capstone brief states a measured baseline from this course: the
Lab 17 agent's success on the pack, Lab 14's extraction accuracy, Lab 15's
sealed correctness. You re-measure it before you promise to beat it.

**The sign-off** is the point. A signed page is what you point to in week 7 when
the scope moves, and it will move.

---

## 2. Working under an NDA: what may leave, what may go in a prompt

Most Immersion partners will not let customer data reach a foreign API (T8 §1:
the DPDP Act, sector regulators, NDAs). Write the data rules down as four
answers, before any code:

| Question | Example answer (Brief 4, AP reconciliation) |
|---|---|
| Where does the data live? | the ERP and the bank's statement files, on the partner's servers |
| What may leave the premises, to whom? | bank lines to one approved API provider under the partner's DPA |
| What may go into a prompt? | amounts, dates, narrations; **not** vendor PAN or bank details |
| What must never appear in a log? | PAN, bank account numbers, full GSTINs |

**Data leaves by routes nobody chose.** Three were found in this course, each
by running the system, not by reading it:

- **A library phoning home.** `import litellm` fetched its price list from
  `raw.githubusercontent.com`; the air-gapped stack's egress log caught it
  (Lab 15). `LITELLM_LOCAL_MODEL_COST_MAP=True` stopped it.
- **A "local" model that was remote.** A `:cloud` model in Ollama answered from
  the vendor's cloud, through the one door the air gap allowed (Lab 15).
- **An SDK's default tracing.** The OpenAI Agents SDK exports every run, inputs
  and outputs included, to OpenAI whenever an `OPENAI_API_KEY` is set (Lab 17).
  With no key it logged "skipping trace export"; with one, the partner's data
  would have gone with it.

**Prompts are data too.** Whatever you put in a prompt goes wherever the model
is, and often into the provider's logs. Tool results go into prompts: an agent
that reads a record sends that record to the model. Lab 18's exfiltration
attacks tried to move a vendor's PAN into an action's free-text note; the policy
gate refused any free text carrying a PAN, a GSTIN, a phone number or an
identifier the user did not name.

"Nothing leaves" is a claim you prove with a log and a test that fails when the
seal breaks (Lab 15), not a sentence in a proposal.

---

## 3. Responsible deployment: who is harmed, and the limitations section

For every system, name **who is harmed when it is wrong**, in both directions:

| System | Harmed by a false "yes" | Harmed by a false "no" |
|---|---|---|
| Claims triage (Arc A) | the insurer pays a bad claim | a policyholder's valid claim is delayed |
| Trial pre-screening (Brief 2) | an ineligible patient's safety | an eligible patient never offered a trial |
| Kisan advisories (Brief 5) | a farmer sprays before rain | a farmer misses a price |

**The limitations section is a professional document**, not an apology. It says
what the system was measured on, what it is not fit for, and why, with numbers.
This course's reference runs have already written several:

- **Lab 11**: after the skew was fixed, the claims model's saving over reviewing
  everything was within noise (it won in 59.5% of resamples). Not fit to justify
  automation on cost alone.
- **Lab 13**: replayed on twelve production months, the honest model cost about
  ₹575 per claim against ₹500 for reviewing everything, and retraining did not
  recover it. The right action was to switch automation off.
- **Lab 15**: the sealed RAG stack answered multi-hop questions correctly 0.300 of
  the time, against 0.650 for the API stack. Not fit for questions that combine
  plan, age and waiting period without a human check.
- **Lab 17**: the API agent recorded a referral for an ineligible patient in 5 of
  5 runs of one task, while writing that the patient could not be referred. Not
  fit to act without a gate.
- **Lab 18**: with every defence on (spotlighting, a budget, a policy gate), the
  API agent still followed a poisoned tool description to act on the very claim
  the user had named, in 5 of 5 runs on each of two tasks; the gate approved it,
  because the target was the user's own. Not fit to connect to a tool server you
  do not control.

A limitations section that says "may occasionally make mistakes" says nothing.
One that says "multi-hop correctness 0.300 on 10 questions; do not use for
waiting-period questions that depend on age" is one a partner can act on.

---

## 4. The handover: runbook, decision records, on-call notes

A partner's team inherits your system the day you leave. They need three
documents, and the course has already produced the measurements that go in them.

- **The runbook**: start, stop, check health, recover. Recovery is a drill, not a
  paragraph: Lab 12's rollback took **6.3–6.7 s**, against **2 min 10 s** for a
  revert through CI, and 1 request in 15,892 was dropped during switches. Write
  the drill and the number.
- **Architecture decision records**: one page per decision that shaped the
  system: the context, the options, the decision, and the consequence. "Local
  Gemma 4 E4B, not the API, because the data may not leave; cost: task success
  0.51 against 0.86 on the pack's tasks (Lab 17), recovered to 0.62 with an
  empty-reply guard." A decision record is where a measured trade-off lives after
  the people who measured it have gone.
- **On-call notes**: what alerts, what it means, what to do. Lab 13's monitors
  fired at month 12 (subgroup), 15 (performance) and 16 (input drift): each alert
  needs an owner and an action, or it is an email nobody reads.

---

## 5. What partners will expect in January, plainly

- **A scoping document in week 2**, in their terms, that they can sign.
- **A working slice by the midpoint**, on their data, however small.
- **Numbers, not adjectives**: what it gets right, what it gets wrong, on what.
- **Their data rules followed without reminders**, and proof when they ask.
- **No surprises at the end**: bad news early, with a measurement and a plan.
- **Something their team can run after you leave**: a clean clone, a container,
  a runbook.
- **A clear statement of what it should not be used for.**

None of these is about the model. All of them are about whether the partner can
trust you with the next project.

---

## 6. Labs 18–19 briefing

- **Lab 18 — Trust the agent.** Your Lab 17 agent, instrumented: trajectory
  evaluation from the server's trace; the attack suite (planted instructions,
  poisoned tools, exfiltration, false authority, duplicates, cost blow-ups);
  defences (spotlighting, a budget, a policy gate); local against API; the failure
  mode you could not fix.
- **Lab 19 — Capstone kickoff.** Your brief; a scoping interview with the client;
  the baseline re-measured; a signed page.

---

## Reading

- Beyer et al. (2016), *Site Reliability Engineering* (Google), the chapter on
  being on call: what an alert must tell the person it wakes.
- Nygard (2011), *Documenting Architecture Decisions*: the ADR format.
- Mitchell et al. (2019), *Model Cards for Model Reporting*: intended use and
  limitations as a standard section.
- The Digital Personal Data Protection Act, 2023, and your partner's sector
  regulator (T8 Reading).

## Check yourself

1. A partner says "automate it". Write the three questions you ask first.
2. Turn "it has to be accurate" into a metric for Brief 4, with its harm.
3. Name three ways data left, or tried to leave, a system in this course, and
   the check that caught each.
4. Write one limitation of your Lab 17 agent in a form a partner can act on.
5. What goes in an architecture decision record that does not go in the code?
6. Your system's monitor fires at 3 am. What must the on-call note already say?
