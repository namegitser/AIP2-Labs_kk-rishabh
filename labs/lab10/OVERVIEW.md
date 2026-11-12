# Lab 10 — Build It with an Agent
### Note for students · read before the lab

> **In one line.** A coding agent writes in a minute what took you most of an
> hour in Lab 9, and it will be wrong in ways its tests cannot see. Today you
> measure both halves: the speed, and the cost of trusting it.

> **Working through the lab?** [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is
> provided and what is yours, and [`REVIEW_CHECKLIST.md`](REVIEW_CHECKLIST.md)
> is how you read a diff you did not write.

---

## Why this lab exists

In Lab 9 you built a service contract by hand and kept a time log. That log is
now a baseline. Today the same class of work is done by Claude Code, Codex,
Gemini CLI or a chat window, and your job changes: you write the **spec** and
the **tests**, you instruct, and you **review**. That is what engineering with
agents looks like in industry, and most people who do it measure none of it.

Part A is a controlled comparison. The agent redoes Lab 9's contract from the
same test file. In the reference, three agents took **51, 65 and 87 seconds**
and all three passed 15 out of 15. Then the review found that one bounded
claim amounts at the largest value in the sample (a real ₹25-lakh claim would
be refused in production), and another accepted a claim larger than its sum
insured because that still rejected the test's example. **Green is not the
same as right.** Finding what the tests cannot see is your part of the job.

Parts B to D are the real exercise: a new service, the **Policy History API**,
built spec-first. Your team turns a client's brief into a precise spec and a
test suite *before* any agent writes code. The agent implements until your
tests pass. Then you run the **client's own acceptance tests**, which you have
not seen. Every failure is one of two things, and telling them apart is the
skill:

- a **defect**: your spec said it, and the service does not do it
- a **spec gap**: your spec never said it, so the agent guessed

The brief is ordinary and it contains traps: data that must never leave the
service, dates it must refuse to answer for, a window defined in one careful
sentence, a latency target, and data that must not be built into the image.

---

## What you will build

- **An `AGENTS.md`** at the repo root that tells any agent how this repository
  works: the container, the disabled pip, the ports, the rule about tests
- **A measured comparison**: your Lab 9 Part A by hand against the same task
  with an agent, including the time to write the prompt and review the diff
- **`SPEC.md` and a red test suite**, written before any implementation
- **The Policy History service**, implemented by an agent, reviewed by you,
  containerised with its data on a volume
- **A defect log** where every finding says what it was, how severe, and who
  found it: your review, your tests, the client's tests, or the agent itself

---

## How to approach it

**Write the spec for the reader who will not ask questions.** The agent will
not ask what "the last 365 days" means. It will decide, silently. Every
sentence in the brief should land in your spec as something testable, or in a
list of things you deliberately left out.

**Make the tests fail first.** A test suite that has never been red has not
been shown to test anything. Run it before the agent starts, and keep the
output.

**Review the diff, not the summary.** Every agent in the reference ended with a
confident summary. One said "nothing left unverified"; its bounds would have
refused real claims.

**Log as you go.** Time, tokens, cost, and what it got wrong, per task, written
when it happens. Reconstructed logs are fiction, and they read like it.

**Keep the roles.** Driver prompts the agent; navigator holds the spec and says
when it is done; skeptic reads the diff and keeps the defect log. Rotate at
every part.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T6 §1**: what an agent is | a loop with tools; knows only its context; stops when *it* thinks it is done | Setup and Part A |
| **T6 §2**: spec-first | the tests are the contract, and the gaps between tests become defects | Parts B–C |
| **T6 §3**: context engineering | `AGENTS.md`: every review finding is a candidate rule | Setup and Part D |
| **T6 §4**: review discipline | green is not the same as right; review the diff | Parts A and D |
| **T6 §5**: measuring productivity | time to green includes the review; defects are counted | Throughout |
| **T5 §6–7**: the contract, the image | 422 not 500; no data in the image; serving dependencies | Part C |

---

## Hints

- **Put the environment in `AGENTS.md`, not in every prompt.** In the reference,
  with the course `AGENTS.md` in place, all three agents ran every test
  through `docker compose exec dev` and none of them tried pip.
- **Ask the agent to report what it could not verify.** It gives the review a
  starting list. Then check the claims it says it *did* verify.
- **The brief's "never" list is a test you should write.** Scan every response
  body for the forbidden words.
- **"Tests pass in the container" is not "the image runs."** The service image
  installs only the serving dependencies. Build it and start it.
- **An agent that edits a test to make it pass has not passed it.** Check
  `git diff --stat -- '*test*'` after every run.
- **Keep your Lab 9 branch safe.** Part A runs on a throwaway branch.

---

## What separates a good report from an adequate one

- An adequate report says the agent was faster. A good one gives time to green
  **including prompt-writing and review**, against the Lab 9 log, and counts the
  defects that came with the speed.
- An adequate report lists the client tests that failed. A good one classifies
  every failure as **defect or spec gap**, and shows the spec line that was
  missing.
- An adequate report says the code was reviewed. A good one lists what the
  review found **that no test could have found**.
- A good report ends with the lines it would now add to `AGENTS.md`.

---

## Questions we will discuss

1. The agent took a minute; your review took twenty. Where did the time go,
   and could any of it have been saved without accepting more risk?
2. Which of your client-acceptance failures were spec gaps? What would it have
   cost to find each one after deployment?
3. One reference agent capped claim amounts at the largest value in the sample.
   Would your tests have caught it? Would the client's? What would?
4. If agents write most of the code, what is the scarce skill on your team?
