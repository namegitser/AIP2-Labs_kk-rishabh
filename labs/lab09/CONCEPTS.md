# Lab 9 — Concepts
### Keep this open while you work

| Concept | In the code | In the theory |
|---|---|---|
| The bundle: the threshold travels with the model | `bundle.py`, `artifacts/bundle/` | T5 §5 |
| The contract | `app.py::Claim`, `Batch` | T5 §6 |
| 422 vs 500 | `test_contract.py` | T5 §6 |
| Refuse at the door: `extra="forbid"` | `Claim.model_config` | T5 §6, §4 |
| Liveness vs readiness | `/health`, `/ready` | T5 §6 |
| Load once, at startup | `lifespan` | T5 §6 |
| Pydantic and postponed annotations | top of `app.py` | — (found building it) |
| What an image is: layers | your `Dockerfile` | T5 §7 |
| The build context and `.dockerignore` | `Dockerfile.dockerignore` | T5 §7 |
| Multi-stage builds, slim bases | your `Dockerfile` | T5 §7 |
| The dependency groups | `pyproject.toml` | T5 §7 |
| Non-root, `HEALTHCHECK` | your `Dockerfile` | T5 §7 |
| Where `localhost` is | `load.py`, `cold_start.py` | T5 §7 |
| Cold start | `cold_start.py` | T5 §8 |
| Percentiles, throughput, the knee | `load.py` | T5 §8 |
| Batching | `/predict/batch` | T5 §8 |
| Rebuilt image vs same model | Part D | T5 §2, §7 |

---

## The bundle: the threshold travels with the model

Lab 8 ended with a number that matters more than the AUC: the cost-optimal
threshold. If the service does not know it, somebody types `0.5`, and Lab 8
measured 0.5 at **₹6,451 per claim against ₹500 for no model at all**.

So the unit you deploy is not `model.joblib`. It is a **bundle**: the model
plus `metadata.json`, holding the feature order, which columns are
categorical, the threshold, and the fingerprint that proves which model it is.
The service reads all of it at startup and hard-codes none of it. In Lab 9 the
bundle is a DVC stage, so it is rebuilt whenever the model or the threshold
changes, and never by hand.

---

## The contract

**What it is.** The request schema is the promise your service makes about
what it accepts. In FastAPI that promise is a Pydantic model: the `Claim`
class **is** the contract. Types, allowed values and bounds are checked
**before your code runs**, and a violation becomes a 422 with a list of what
is wrong, field by field.

**Choose the tightest honest type.**

- An unknown category (`plan="diamond"`) must be refused at the door. Passed
  through to the model it would not crash anything. The tree would simply
  send it down some branch and return a confident, meaningless probability.
- A bound should admit every real claim and reject every typo. A
  `claim_to_si_ratio` of 3.0 is not an unusual claim, it is a bug upstream.

**Where to get the values.** From the data. Literals typed from memory drift
from reality, just as the pin in "pinning from memory" below did.

---

## 422 vs 500

| Status | Tells the caller | What a well-built client does |
|---|---|---|
| **422** Unprocessable Entity | *your request is wrong* | fixes the request; does **not** retry |
| **500** Internal Server Error | *we broke* | retries, often automatically, with backoff |

If a malformed request produces a 500, every client with retry logic sends it
again, and again. One bad upstream deploy becomes a retry storm against your
service. **Malformed input must never be a 500.** Ten of the fifteen contract
tests exist to make sure of that.

FastAPI returns 422 for everything Pydantic rejects, including a body that is
not JSON at all. Your job is to make sure Pydantic rejects everything it
should, and nothing it should not.

---

## Refuse at the door: `extra="forbid"`

By default Pydantic **ignores** fields it does not know. For most APIs that is
friendly. Here it is dangerous: a client that sends `assessor_note_length` has
misunderstood *when this model runs* (Lab 8's leak). Silently dropping the
field hides a caller that is building on a wrong assumption. With
`model_config = ConfigDict(extra="forbid")`, it gets a 422 that names the
field, and the misunderstanding surfaces on day one.

---

## Liveness vs readiness

| | Question | Fails when | What the orchestrator does |
|---|---|---|---|
| `/health` (liveness) | is the process alive? | it has hung or crashed | **restarts** the container |
| `/ready` (readiness) | can it answer correctly *now*? | the model is not loaded yet, or is reloading | **stops sending traffic**, and waits |

Conflate them and one of two things happens. Either a slow model load gets
the container killed and restarted in a loop, or traffic arrives before the
model does and every early request fails. Docker's `HEALTHCHECK` here points
at `/ready`: "healthy" should mean "can do its job", not "has a pulse".

---

## Load once, at startup

The model is loaded in FastAPI's `lifespan`, before the server accepts
requests, not lazily inside `/predict`. A lazy load makes the first user wait
for it, and makes `/ready` lie. The reference service loads its model in
about half a second and is ready 1.2–1.6 s after `docker run`.

---

## Pydantic and postponed annotations

`from __future__ import annotations` turns every annotation into a string, to
be resolved later. Pydantic resolves those strings by looking the module up in
`sys.modules`. The contract test loads `app.py` from a file path, the way
tools do, and when a module is loaded like that without being registered
first, Pydantic cannot find `Plan`, `Diagnosis`, and the other aliases. You
get `PydanticUserError: 'Claim' is not fully defined`. This bug turned up
while the reference was being built. The provided test now registers the
module, and `app.py` leaves the import out. Keep it out.

---

## What an image is: layers

An image is a stack of read-only **layers**, one per filesystem-changing
instruction (`COPY`, `RUN`, `ADD`). Each layer stores only what changed, and
the image's size is the sum of its layers. Two consequences:

- **Deleting in a later layer does not shrink the image.** The bytes are still
  in the earlier layer. The course image's first draft ran `chown -R` over the
  environment in its own layer, which duplicated every file: +977 MB.
- **Order is a cache strategy.** Put what changes rarely (the lockfile, then
  the dependencies) before what changes often (your code), and a code edit
  rebuilds in seconds instead of reinstalling everything.

`docker history <image>` shows each layer and its size.

---

## The build context and `.dockerignore`

`docker build … .` first sends **the context**, meaning everything under `.`,
to the Docker engine. Then `COPY . .` copies it into the image. Anything in the
folder can end up in the image: the git history, the DVC cache, MLflow's
database, a `.env` file with API keys, a virtual environment built for a
different operating system.

Write the ignore file as an **allowlist**: ignore everything (`*`), then
re-admit only what the image needs (`!labs/lab09/app.py`, …). A denylist
fails open: the next file somebody adds is included by default. An allowlist
fails closed.

`<Dockerfile>.dockerignore` next to a Dockerfile applies to that Dockerfile
only (BuildKit), so every image in a repo can have its own allowlist.

---

## Multi-stage builds, slim bases

```dockerfile
FROM python:3.12-slim AS builder     # stage 1: has the tools
...build the environment...

FROM python:3.12-slim                # stage 2: starts clean
COPY --from=builder /app/.venv /app/.venv    # take only the result
```

Only the last stage becomes the image. Whatever was needed to *build* (uv,
caches, compilers) stays behind. `python:3.12` (the full image) includes a
C toolchain and hundreds of Debian packages that exist to compile things.
`python:3.12-slim` does not, and your dependencies ship as prebuilt wheels,
so you never compile anything.

**Compile the bytecode at build time** (`UV_COMPILE_BYTECODE=1`), so the
image's first start does not spend its time writing `.pyc` files, possibly
into a directory the non-root user cannot write.

---

## The dependency groups

`pyproject.toml` separates what the **service** needs from what the course
needs:

| Group | Contains | Serving image? |
|---|---|---|
| base `dependencies` | numpy, pandas, scikit-learn, joblib, fastapi, uvicorn, pydantic | **yes** |
| `train` | pyarrow, pyyaml | no |
| `versioning` | dvc, mlflow | no |
| `dev` | pytest, ruff, httpx | no |

`uv sync --frozen --no-dev --no-default-groups --no-install-project` installs
the base set only, **exactly** as `uv.lock` pins it (`--frozen`: fail rather
than re-resolve). The course container installs every group, which is why it
is 1.8 GB and the service need not be.

**Pinning from memory is not pinning.** While building the reference, `uvicorn`
was pinned from memory to a version the lockfile had never resolved. The
lockfile is the source of truth: read versions from it, never from your head.

---

## Non-root, and `HEALTHCHECK`

**Non-root.** By default a container's process runs as root. If the service is
compromised, the attacker is root inside the container, a much shorter step
to the host. `RUN useradd --uid 10001 app` and `USER app` cost nothing. Check
with `docker run --rm --entrypoint id <image> -u`, which should not print `0`.

**`HEALTHCHECK`.** A command Docker runs inside the container on a schedule.
Its exit code decides `healthy` / `unhealthy`, shown in `docker ps`.
`--start-period` gives a slow start a grace period. `python:3.12-slim` has no
`curl`, so use Python:

```dockerfile
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).status == 200 else 1)"
```

---

## Where `localhost` is

Three computers are involved: your **laptop**, the **course container**, and
the **service container** you start with `docker run`. The course container
talks to the laptop's Docker engine, so containers it starts run **on the
laptop**, beside it, not inside it.

| From | To reach the service at `-p 18001:8000` |
|---|---|
| your laptop's browser | `http://localhost:18001` |
| inside the course container | `http://host.docker.internal:18001` (here `localhost` is the course container itself) |
| inside the service container | `http://127.0.0.1:8000` (that is what the `HEALTHCHECK` uses) |

The service must listen on **`0.0.0.0`** inside its container. `127.0.0.1`
there would accept connections only from inside that same container, and the
port mapping would lead nowhere.

**Why 18xxx.** 8000, 8080 and 5000 are the most crowded ports in development.
The reference machine had unrelated projects on all three. A wait loop polling
a port that belongs to somebody else never gets the answer it expects, which
is why `cold_start.py` checks the port first and every wait has a deadline.

---

## Cold start

The time from `docker run` to the first successful `/ready`: starting the
container, starting Python, importing numpy, pandas and scikit-learn, and
loading the model. It is what a restart, a deploy or a scale-up costs before
the new copy can take traffic. The reference measures it at 1.2–1.6 s, with
about 0.5 s of that loading the model.

---

## Percentiles, throughput, the knee

**Why percentiles.** The mean hides exactly the requests users complain about.
p95 is the latency 1 request in 20 is worse than. At one page-load triggering
20 calls, p95 is the typical *worst* call a user sees on every page.

**Closed-loop load.** `load.py` runs N workers that each wait for an answer
before sending the next request, so offered load rises with N. Raise N and
watch two numbers:

- **throughput** rises, then flattens once the single worker process is busy
  all the time
- **latency** is flat until then, and after that it grows roughly in
  proportion to N. Requests are queueing.

The point where throughput stops rising and latency starts climbing is **the
knee**. Past it, more clients buy only longer waits. This follows from
Little's law, *concurrency = throughput × latency*: at a fixed maximum
throughput, every extra concurrent client adds latency.

**Size it to the real workload.** Aurora files 2,000 claims a day, which is
0.023 claims per second. Before you optimise anything, work out what the
workload actually is.

---

## Batching

The cost of a request is mostly **per request**: HTTP parsing, validation, one
DataFrame construction, and one `predict_proba` call with its Python
overhead. Only a small part is per claim. Send 50 claims in one request and
you pay the per-request cost once. The reference measured batches of 50 at
about **26× the throughput** of single requests, **at lower p95 latency**. For
a nightly re-scoring job, batching is the whole answer. For a claim being
filed interactively it is not available, which is why the service has both
endpoints.

---

## Rebuilt image vs same model

When a teammate rebuilds the image from the repo, the **image digest** will
differ: files carry build timestamps, and layers are not bit-reproducible by
default. That is fine, because the digest is not what you care about. What
you care about is **which model the service is running**, and `/metadata`
reports its fingerprint. Same fingerprint, same model, bit for bit, which is
Lab 8's guarantee carried through to the running service.

To run the *identical image* somewhere else, move the image itself: push it to
a registry (Lab 12), or `docker save` / `docker load` it.
