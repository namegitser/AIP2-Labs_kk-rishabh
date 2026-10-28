# Lab 9 — Serve It, Contain It
### Note for students · read before the lab

> **In one line.** A model nobody can call is a file. Today it becomes a
> service with a contract, in an image a stranger can run, with numbers for
> how fast it answers and what it costs to start.

> **Working through the lab?** [`CONCEPTS.md`](CONCEPTS.md) is the reference to
> keep open beside your editor, and [`CODE_GUIDE.md`](CODE_GUIDE.md) says what
> is written for you and what is yours.

---

## Why this lab exists

On Monday you made the model reproducible. Nobody at Aurora can use it yet:
the claims system is written in another language, runs on another machine,
and wants to send a claim over HTTP and get a decision back. Between your
`model.joblib` and that request sit three problems. Industry keeps
rediscovering all three, usually in production.

**The contract.** What does the service accept, and what does it do with
everything else? A service that passes an unknown plan name to the model gets
a confident, meaningless probability back. A service that answers a malformed
request with a 500 invites every client to retry it, forever. You will write
the contract as a Pydantic class and prove it with fifteen tests. Ten of them
are malformed requests, and all ten must come back as a 422, **never** a 500.
One of them is a client sending Lab 8's leak column. Your service must refuse
it by name.

**The image.** "It runs on my laptop" is where Lab 8 started. A colleague's
first Dockerfile is provided. It works, and it is a catalogue of the usual
mistakes: the full Python image, every file in the folder copied in, packages
installed at whatever version is newest today, running as root. You will
build it, measure it, and then write one that is several times smaller,
installs exactly what the lockfile pins, runs as an ordinary user, and tells
Docker when it is actually ready.

**The numbers.** How long does a restart take before the service can answer?
How many claims a second does one process handle, and at what p95? Where is
the knee, the point where more clients buy only longer queues? And the
question that should come first: how much traffic is there? Aurora files
2,000 claims a day. Work out what that is per second before you optimise
anything.

**Built by hand.** No coding agents in this lab. Lab 10 gives you Claude Code,
Codex and ChatGPT for a task of the same kind, and today's time-to-green is
the baseline they are measured against. Keep an honest log of how long each
part takes.

---

## What you will build

- **`app.py`**: a FastAPI service whose `Claim` class is a precise contract,
  with single and batch prediction, and liveness and readiness endpoints
- **A bundle stage** in your DVC pipeline, so the Lab 8 threshold travels with
  the model and is never retyped
- **A slim, multi-stage, non-root image** with a health check and an
  allowlisted build context, measured against the naive one
- **A measured service**: cold start, memory, and a load table across
  concurrency levels and batch sizes, with the knee identified
- **A second laptop** that rebuilds the image from your repo and serves the
  **same model**, shown by its fingerprint

---

## How to approach it

**Make the tests your definition of done.** `test_contract.py` is provided and
runs in two modes: in-process against your code, and over real HTTP against
your running container. Green in-process does not mean green in the
container. Run both.

**Measure the naive image before you write your own.** It is tempting to skip
straight to the good Dockerfile. Do not: the comparison table is a
deliverable, and every line of the naive Dockerfile explains one line of
yours.

**Know where `localhost` is.** Three computers are involved today: your
laptop, the course container, and the service container. This is the single
most common source of lost time in this lab. Read CONCEPTS "Where `localhost`
is" *before* the lab.

**Put a deadline on every wait.** Anything that polls for a service to come up
needs a time limit and a check that the port it is polling is actually yours.

---

## Where this comes from in the theory

| Theory | What it claimed | Where you meet it today |
|---|---|---|
| **T5 §5**: the prediction as a product | The threshold is part of the model | Part 0. The bundle carries it |
| **T5 §6**: serving, the contract | Validate at the boundary; 422 is not 500; liveness is not readiness | Part A. `Claim`, and fifteen tests |
| **T5 §4**: what the model may know | A leak can come back through the API | Part A. `extra="forbid"` refuses it |
| **T5 §7**: what an image guarantees | Pinned, minimal, non-root, health-checked; the context is an attack surface | Part B. Naive vs slim, measured |
| **T5 §8**: load, latency, batching | Percentiles not means; the knee; batch when you can | Part C. The load table |
| **T5 §2**: reproducibility | Same inputs, same model, now as a running service | Part D. The fingerprint via `/metadata` |

---

## Hints

- **The starter already passes 3 of the 15 tests.** They are requests FastAPI
  rejects before your code runs. Do not read "3 passed" as progress.
- **Pydantic ignores unknown fields by default.** That is the one default in
  this lab you must change, and a test tells you which.
- **Look the categories up in the data.** Typed from memory, one of eighteen
  diagnosis groups will be wrong.
- **If the build cannot find `artifacts/bundle`**, your allowlist does not admit
  it, or you have not run `dvc repro` since adding the bundle stage.
- **From inside the course container, the service you just started is not on
  `localhost`.** It is on `host.docker.internal`.
- **Run the load test against the container, not the dev server.** `--reload`
  and a shared CPU change the numbers.
- **Batching changes the throughput by more than an order of magnitude.**
  Before you conclude the service is slow, look at what each request is made
  of.

---

## What separates a good report from an adequate one

- An adequate report says the image is smaller. A good one says **which
  decision bought how much**: the base image, the context, the dependency set.
- An adequate report gives a load table. A good one names **the knee**,
  explains it with Little's law, and then **sizes the service to Aurora's
  real volume**, and notices how far below the knee that is.
- An adequate report says the teammate's container works. A good one shows
  the **fingerprint** matches, and explains why the image digest does not have
  to.

---

## Questions we will discuss

1. A 500 invites a retry and a 422 does not. What else in your service could
   still produce a 500, and how would you find it before a client does?
2. The service is single-process and saturates around a hundred claims a
   second. Aurora needs 0.023. What would you actually do with the headroom?
   Anything at all?
3. Your teammate's image has a different digest and the same model. Your
   auditor asks, "Is production running the model you validated?" Which
   evidence do you show?
4. The naive image installed the newest scikit-learn at build time, and today
   that happens to match the pickle. What happens the week it does not? When
   would you find out?
