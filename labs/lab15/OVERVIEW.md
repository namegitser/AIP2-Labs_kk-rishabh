# Lab 15 — The Air-Gapped Stack
### Note for students · read before the lab

> **In one line.** Aurora, the service you built in Module 1, runs end to end on
> your laptop with no way to reach the internet: local model, local
> embeddings, one `docker compose up`. You prove the air gap with a log, measure
> what it costs in answer quality against the API stack, and size the hardware
> for 2,000 questions a day.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what is provided and
> what is yours.

---

## Why this lab exists

In Lab 14 you measured models. Today you measure a **system**, and a claim about
it: "nothing leaves the building". That claim is what a partner under the DPDP
Act, a sector regulator or an NDA will ask you to stand behind, and "we use a
local model" does not prove it. The model is one component. The web framework,
the LLM client library, the embedding call and the runtime itself can each open
a connection nobody asked for. The reference found one in the first minute.

So the lab has three questions, in order:

1. **Can it run sealed?** Aurora in containers, on a network with one door in and
   one door out, the out-door leading only to the model runtime on your laptop.
2. **Can you prove it?** Four tests, each of which fails loudly if the seal
   leaks, and a log of every outbound attempt.
3. **What did it cost?** Module 1's own RAG evaluation on the 45 golden
   questions, the sealed stack against the API stack, graded by the same judge,
   and the hardware 2,000 questions a day would need.

**Where it sits.** Lab 18's stretch runs its defended agent inside this
stack, and it is the shape of most capstones with a real partner.

---

## What you will build

- **The sealed stack**: `compose.airgap.yaml` running Aurora, an nginx gateway
  (the only container that can see outside, and it forwards to one place), and
  an egress logger that records and refuses every attempt to leave
- **The proof**: four tests of the seal, including one that *fails* until you
  fix something outside Docker
- **The quality delta**: the same 45 questions answered sealed and by the API
  stack, graded by one judge, on Module 1's metrics
- **The sizing sheet**: questions per hour at 1 and 4 clients, and the hardware
  for 2,000 questions a day, against what the API would cost

---

## How to approach it

**Read the compose file before you run it.** It is about 120 lines, and every line is a
decision about what may talk to what. The lab is mostly about those decisions.

**Try to break the seal.** A test that cannot fail proves nothing. For each proof,
first make it fail on purpose (point Aurora at the API, use a `:cloud` model,
remove the environment variable that silences a library), then show it passing.

**Grade the way Module 1 did.** The evaluation is Module 1's own code and
metrics. The only change is that answering and grading are split, and the
split is the interesting part: grading needs an API, production must not.

**Size from measurements, and state the assumptions.** 2,000 questions a day is
not 2,000 spread evenly over 24 hours. Say what peak you assumed, and why.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T8 §1**: why local | The law and the contract decide what may leave | the whole lab |
| **T8 §5**: the OpenAI-compatible endpoint | Swapping the model is configuration | Part A: models chosen in compose |
| **T8 §6**: hidden costs | Libraries phone home; `:cloud` models are remote | Part B |
| **T8 §7**: when local wins | Quality, cost, latency, operational burden | Parts C–D |
| **T5 §7**: what an image guarantees | Only what went into it | Part A: no torch, no eval set in the image |
| **T7 §3**: observability | Evidence, not assertions | Part B: the egress log |

---

## Hints

- **Containers on an `internal` network cannot publish ports.** That is why the
  gateway exists: it is the one door in as well as the one door out.
- **Compose substitutes `$` in inline config.** nginx variables in
  `compose.airgap.yaml` are written `$$`. The reference lost ten minutes to it.
- **The seal around the containers is not a seal around the runtime.** Ollama
  runs on your laptop, outside Docker, with your laptop's internet access. Find
  out what that allows.
- **The first question is slow.** Aurora builds its index on first use, which
  means embedding the whole corpus through the local runtime.
- **Local is not always slower.** Measure before you write it down.

---

## What separates a good report from an adequate one

- An adequate report says the stack is air-gapped. A good one shows **four
  tests, each first failing, then passing**, and the egress log.
- An adequate report compares correctness. A good one compares **every Module 1
  metric**, says which differences are inside the noise of 45 questions, and
  names the question types where local loses.
- An adequate report says "a GPU server". A good one derives the hardware from
  measured questions per hour and a **stated peak**, and puts the API's cost for
  the same volume beside it.
- A good report says what the evaluation could not prove, starting with the
  judge that lives outside the air gap.

---

## Questions we will discuss

1. Your stack passed every container-level test while its model runtime could
   still reach the internet. Whose job is that last seal, and how would you
   prove it on a partner's server?
2. Grading used an API judge. For a real partner's data that is not allowed.
   What would you do instead, and what would you lose?
3. The sealed stack scored close to the API on 45 questions. What evidence would
   you need before telling a partner it is "as good"?
4. At what daily volume does the API become cheaper than owning the hardware,
   and what did you leave out of that sum?
