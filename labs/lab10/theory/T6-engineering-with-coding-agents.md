# T6 — Engineering with AI Coding Agents
**AI in Practice 2 · Theory 6 · 90 minutes · Week 2**

> **Prepares you for:** Lab 10, and every lab after it
> **Assumes:** Labs 8–9, including your Lab 9 time log. We are going to measure
> coding agents the way Lab 8 measured a model: against a baseline, on a task
> with a contract, with the defects counted.

---

## Running order

| Min | Segment |
|---|---|
| 0–10 | §1 What a coding agent is, and what that implies |
| 10–25 | §2 Spec-first: the tests are the contract |
| 25–40 | §3 Context engineering: `AGENTS.md` and the environment |
| 40–65 | §4 Review discipline: green is not the same as right |
| 65–80 | §5 Measuring productivity honestly |
| 80–85 | §6 Access, cost and failure modes of the tools themselves |
| 85–90 | Labs 10–11 briefing |

Every number in this lecture comes from running Claude Code, Codex CLI and
Gemini CLI on this course's own tasks, with the same prompt and repository
rules, in the course container. The runs, tokens and diffs are in the lab's
reference record.

---

## 1. What a coding agent is

Claude Code, Codex CLI and Gemini CLI are the same machine with different
engines: **a language model in a loop, with tools**. Each turn, the model
reads what it has in context, decides on an action (read a file, edit a file,
run a shell command), sees the result, and decides again, until it judges the
task done.

Three consequences follow, and the rest of the lecture is built on them.

1. **It knows only what enters its context.** Your repository's conventions,
   the fact that pip is disabled, that services run in a container, that one
   file must not be touched: none of it exists for the agent unless it reads it.
   (§3)
2. **It stops when *it* thinks the task is done.** Its definition of done is
   whatever you gave it: usually "the tests pass". If the tests are not the
   whole contract, the agent will satisfy the tests and not the contract. (§2)
3. **Its report of what it did is generated text, not a log.** "All tests pass,
   nothing left unverified" is a claim, to be checked like any other. (§4)

The loop is cheap to run and fast. Part A of Lab 10 (finish Lab 9's service
contract from its test file) took the three agents **51, 65 and 87 seconds**,
against a by-hand budget of 50 minutes. The speed is real. What it buys you is
the rest of this lecture.

---

## 2. Spec-first: the tests are the contract

The working pattern for this course, and increasingly for industry:

```
brief (the client's words)
   → SPEC.md      your team's precise reading: interfaces, errors, edge cases, what is excluded
   → tests         the spec, executable, written BEFORE any implementation, and run RED
   → the agent     implements until the tests are green
   → review        you read every line of the diff
   → the client's own acceptance checks
```

**Why the tests come first.** Written after the code, tests describe what the
code does. Written before it, they describe what it must do, and they are the
only definition of done an agent can check for itself.

**Why the tests are not enough.** Every test suite is a sample of the spec. An
agent optimises exactly what is measured, so the gaps between the tests become
the defects. Part A's three agents all passed the same 15 contract tests:

| Agent | What the tests checked | What the agent did outside them |
|---|---|---|
| Gemini CLI | a ratio of 3.0 is refused | refused anything above **2.0**, which lets through 1.5, a claim above its sum insured. Its summary: the limit "effectively filters out the test value of 3.0" |
| Codex CLI | malformed values are refused | bounded every number to **the range seen in the sample**: a genuine ₹25-lakh claim or a 45-day stay would be refused in production |
| Claude Code | the contract holds | wide bounds with the data ranges in comments: the design a reviewer wants |

One run each, on one task: an anecdote with numbers, not a ranking of tools.
Run it again and the defects move. The *kinds* of defect do not.

Two of three are defects no test in the suite could catch, and both are
wrong in opposite directions. **The spec must say what the tests do not**: here,
"bounds are domain limits, not sample limits".

**Spec gaps vs defects.** When a client's acceptance check fails, ask whether
your spec said it. If it did, the implementation is wrong (a defect). If it did
not, your spec was incomplete (a gap), and the agent had to guess. Lab 10
classifies every failure this way, because the fix is different: a defect is
fixed in code, a gap in the spec, and then in code.

---

## 3. Context engineering

An agent's behaviour is mostly determined by what is in its context when it
starts. The repository's rules belong in a file every agent reads:

| Tool | Reads at start |
|---|---|
| Claude Code | `CLAUDE.md` |
| Codex CLI | `AGENTS.md` |
| Gemini CLI | `GEMINI.md` |

The course's `AGENTS.md` (Lab 10) says, among other things:

- run every Python command as `docker compose exec dev <cmd>`; never on the host
- never `pip install`; to add a dependency, edit `pyproject.toml` and `uv lock`
- ports 18000–18099 only; every wait has a deadline
- never edit, skip or weaken a test; never touch other projects' containers
- end with a summary that separates what you ran from what you believe

**Measured: all three agents followed the environment rules.** Every test run
went through `docker compose exec dev`; none tried pip; none edited a test.
The rules they broke were the ones not written down: one left its scratch
script in the repository root; one deleted the provided docstrings while
rewriting a section. Both are now candidate lines for `AGENTS.md`, which is
how the file grows: **every review finding is a candidate rule.**

**Scoping a task.** An agent does best with one outcome, one command that
proves it, and a named set of files it may change. "Finish the section below
the banner in `app.py` until this command passes" completed in about a minute.
"Build the whole service" is a sequence of such tasks.

---

## 4. Review discipline: green is not the same as right

Reading a diff you did not write is now a core engineering skill. Review the
**diff**, never the agent's summary of it. Lab 10's checklist, in the order that
catches the most for the least time:

1. **What did it change that it was told not to?** Tests, files outside scope,
   dependencies (is each one real, pinned, needed, in the right group?).
2. **Does it do what the spec says, not only what the tests check?** Edge
   cases, defaults, hard-coded values, bounds from the sample instead of the
   domain.
3. **What could leak or break?** Response fields (a `to_dict()` that returns
   every column), error messages echoing internals, anything built from user
   input (paths, SQL, shell), secrets, data in images.
4. **Will it run somewhere else?** Imports that exist in the dev environment but
   not in the image: the course container has every dependency group; the
   service image has only the serving set. In-process tests cannot see this.
5. **Is it the simplest thing that works?** Scratch files, dead code,
   per-request work that belongs at startup.
6. **Did it tell the truth?** Rerun every "tests pass" yourself. Look for
   "verified" claims it could not have made.

**The security failure modes of generated code** are the ordinary ones, arriving
faster: over-broad data exposure, injection through string-built queries or
paths, secrets pasted into code, and **dependency hallucination**, a package
name that does not exist, or worse, exists because someone registered the name
an agent tends to invent. The course container's disabled pip and the rule
"never add a package you have not checked exists" are defences against the
last one.

**Agents notice more than they report.** One agent's code comment records that `claims_in_last_90d` ranges
"1 .. 6" in the data. A minimum of 1 for a count of *earlier* claims is
impossible, and it is exactly the bug you find in Lab 11. The agent wrote it
down and moved on. Reviewers who read comments find things.

---

## 5. Measuring productivity honestly

"It felt faster" is not a measurement. METR's 2025 randomised trial with
experienced open-source developers found that developers using AI tools took
**19% longer** on their own real tasks, while estimating afterwards that they
had been about 20% *faster*. Perception and measurement disagreed in sign.
That study does not settle the question for your work. It settles that the
question needs data.

What Lab 10 measures, per task:

| Measure | Why |
|---|---|
| **Time to green**, including writing the prompt and the review | the agent's wall time alone flatters it |
| **Defects found in review**, and by whom (you, your tests, the client, the agent) | a fast wrong answer is not productivity |
| **First-pass client acceptance** | how much of the spec the agent met before you corrected it |
| **Tokens and cost**, as the tool reports them | the marginal cost of a task |
| **One thing it got confidently wrong** | every run in the reference had one |

Part A, measured (same task, same prompt, same rules):

| | Claude Code | Codex CLI | Gemini CLI |
|---|---|---|---|
| Time to green | 51 s | 65 s | 87 s |
| Contract tests (rerun independently) | 15/15 | 15/15 | 15/15 |
| Cost reported by the tool | US$0.32 | — (subscription) | — (free-tier key) |
| Defects found in review | 0 blocking; 1 unflagged observation | 1: bounds fitted to the sample | 3: test-tuned bound, stray file, deleted docs |

Part C, a new service (the Policy History API from Lab 10) built from the
same client brief, measured two ways:

| | Claude Code | Codex CLI | Gemini CLI |
|---|---|---|---|
| **Given brief + spec + tests**: client acceptance, first pass | **20/20** | **20/20** | **20/20** |
| time · cost | 164 s · US$0.59 | 293 s · subscription | 190 s · free-tier key |
| **Given the brief only**: client acceptance, first pass | **16/20** | **10/20** | not run |
| why the brief-only runs failed | its own field names | field names, 400 instead of 422, "filing order" by date instead of id | |

Every brief-only failure was a **spec gap**: a decision the brief left open,
made silently. That is the measured value of writing the spec first. With the
spec, the review still found what the tests could not: one service held the
whole extract in memory, outcomes and free text included; one checked errors
in a different order from its spec; one swallowed a load failure; and one did
per-request work that belonged at startup, **4.5× lower throughput** at 8
clients (309 against ~1,400 requests/s).

(Caveat on the 20/20s: the reference spec was written by the author of the
client's tests, so it had no gaps. A student spec will, which is the lab.)

---

## 6. The tools fail too

Measured while building the reference, all in one afternoon:

- An agent launched from inside another agent's session inherited its
  environment and failed to authenticate, while the login check said
  "logged in".
- One CLI's configured default model was not available on the account's plan.
  The error was clear; the fix was one flag.
- One CLI's personal sign-in route had been withdrawn by its vendor; an API key
  worked.

Plan for access problems before the lab, not in it. Keep a fallback: a chat UI
where you paste and run commands yourself always works, and your log will
show what it cost you. In week 4 you add a local model on your own laptop,
where no vendor can withdraw the route.

---

## 7. Labs 10–11 briefing

- **Lab 10 — Build it with an agent.** Part A: redo Lab 9's contract with an
  agent, and compare with your Lab 9 time log. Parts B–D: a new service, the
  Policy History API, spec and tests first; the agent implements; then the
  client's acceptance tests, which you have not seen; then review. Every
  failure is classified as a defect or a spec gap.
- **Lab 11 — The skew.** Agents allowed. Find why `claims_in_last_90d` means two
  things, measure what it costs, make it one definition, and write the tests
  that stop it coming back.

---

## Reading

- METR (2025), *Measuring the Impact of Early-2025 AI on Experienced
  Open-Source Developer Productivity*. Read the method before the headline.
- Anthropic, *Claude Code: best practices for agentic coding*; OpenAI, *Codex*
  documentation on `AGENTS.md`. Compare what each tells you to put in the
  context file.
- Your own Lab 9 time log. It is the baseline for everything in Lab 10.

## Check yourself

1. An agent reports "all 15 tests pass, nothing left unverified". What do you do
   before you believe it, and what can it still have got wrong?
2. Two agents pass the same tests. One bounds `claim_amount` at ₹20 lakh, one
   at ₹10 crore. Neither is tested. Which is the defect, and what line in the
   spec would have prevented it?
3. A client acceptance check fails. How do you decide whether it is a defect or
   a spec gap, and why does the answer change what you do next?
4. Your tests pass in the course container and the image crashes on start. Why
   can in-process tests not see this, and which checklist item catches it?
5. The METR study found experienced developers slower with AI tools, while they
   believed they were faster. Name two things in Lab 10's measurement that
   guard against the same mistake.
6. Write the one line you would add to `AGENTS.md` after Part A's findings.
