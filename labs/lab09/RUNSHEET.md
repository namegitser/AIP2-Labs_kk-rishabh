# Lab 9 — Runsheet

**Follow this top to bottom.** Every step says *why*, *what*, *how*, and how
you know you are finished.

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference**: concept → code → theory |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: what is provided, what is yours |
| this file | **the actions**: follow it during the lab |

**Every command runs inside the course container, in `/workspace`**, unless it
says *on your laptop*. Containers you start from in here run **on your
laptop**. From in here, reach them at `host.docker.internal`, never
`localhost` (CONCEPTS, "Where `localhost` is").

**No coding agents today.** Roles as in Lab 8: driver, navigator, skeptic,
rotated every part. The skeptic also keeps **`reports/lab09/timelog.md`**, with
the clock time each part starts and each time a test suite goes green. Lab 10
is measured against it.

---

## The lab in one line

> Serve the Lab 8 model behind a contract that refuses what it should, in an
> image a stranger can run, and put numbers on how fast it starts and how much
> it takes.

---

## Before you sit down

- [ ] `START_HERE_LAB9.md` done: `git pull`, `dvc repro`, base images pulled,
      ports 18000–18002 free
- [ ] CONCEPTS "Where `localhost` is" and "422 vs 500" read
- [ ] T5 §5–§8 skimmed

> ⚠️ **The one that will bite you.** `curl localhost:18001` from inside the
> course container is refused even when your service is running perfectly.
> The service is on your laptop, so use `host.docker.internal:18001`. Read
> that page before the lab, not during it.

---

# 0 · Setup — the bundle — 15 min

**Why.** The threshold you chose in Lab 8 is part of the model. If it lives in
`app.py` as a literal, it will drift from the model it belongs to.

**0.1** Start the time log: `mkdir -p reports/lab09` and write the time.

**0.2** Append two stages to `dvc.yaml`, under the `train` stage, same
indentation:

```yaml
  operating_point:
    cmd: python labs/lab08/operating_point.py
    deps:
      - data/claims/claims.parquet
      - artifacts/lab08/predictions.parquet
      - labs/lab08/operating_point.py
    outs:
      - artifacts/lab08/operating_point.json
  bundle:
    cmd: python labs/lab09/bundle.py
    deps:
      - artifacts/lab08/model.joblib
      - artifacts/lab08/metrics.json
      - artifacts/lab08/operating_point.json
      - labs/lab08/params.yaml
      - labs/lab09/bundle.py
    outs:
      - artifacts/bundle
```

```bash
dvc repro
cat artifacts/bundle/metadata.json
git add -A && git commit -m "Lab 9: operating point and bundle stages" && dvc push
```

> **Checkpoint.** `train` is skipped (nothing changed), and the other two run.
> `metadata.json` shows your fingerprint's first 12 characters in
> `model_version` and your Lab 8 cost-optimal `threshold` (reference: 0.018).

---

# 1 · Part A — the contract — 50 min

**Why.** The request schema is a promise. Everything the service accepts it
must handle correctly, and everything else it must refuse, with a reason.

**1.1** See where you start:

```bash
MODEL_DIR=artifacts/bundle pytest -q labs/lab09/test_contract.py
```

> `12 failed, 3 passed`. The three are requests FastAPI rejects before your
> code runs. They are not progress.

**1.2 — `A1`.** Write `Claim` and `Batch` (CODE_GUIDE §2). Get the categories
from the data with the one-liner in CODE_GUIDE. Decide what happens to fields
the model must not see.

**1.3 — `A2`.** Write `/predict`, `/predict/batch`, `/ready`. Rerun the suite
until it is green, and log the time:

```bash
MODEL_DIR=artifacts/bundle pytest -q labs/lab09/test_contract.py | tee reports/lab09/contract_inprocess.txt
```

> **Checkpoint.** `15 passed, 1 warning`. The warning is a
> `StarletteDeprecationWarning` from inside the test client library. It is
> harmless and it is not yours.

> If you see `PydanticUserError: 'Claim' is not fully defined`, somebody added
> `from __future__ import annotations`. Remove it (CONCEPTS).

**1.4 — `A3`. Look at it.**

```bash
MODEL_DIR=artifacts/bundle uvicorn app:app --app-dir labs/lab09 --host 0.0.0.0 --port 18000 --reload
```

Print a valid claim to paste, in a second terminal inside the container:

```bash
python -c "import sys, json; sys.path.insert(0, 'labs/lab09'); import test_contract as t; print(json.dumps(t.real_claim()))"
```

**On your laptop**, open <http://localhost:18000/docs>. Use *Try it out* on
`/predict`: that claim, then the same claim with `"assessor_note_length": 412`
added. Screenshot the 422 →
`reports/lab09/docs_422.png`. Ctrl-C stops the server.

> Port 18000 is published by the course container, which is why *this* one is
> on `localhost` from your laptop. The service containers in Part B are
> published by `docker run -p`.

> **Done when:** 15 / 15 in-process, the screenshot, and a time in the log.

---

# 2 · Part B — the image — 50 min

**Why.** "Runs on my laptop" is where Lab 8 began. An image is the unit
somebody else can run, and every line of the Dockerfile is a decision about
what they get.

**2.1 — `B1`. The naive image.** Build it cold, and keep the output:

```bash
time docker build --no-cache --progress=plain -f labs/lab09/Dockerfile.naive -t claims:naive . 2>&1 | tee /tmp/naive.log | tail -3
grep "transferring context" /tmp/naive.log | tail -1
docker image ls claims:naive
docker run --rm --entrypoint id claims:naive -u
docker run --rm --entrypoint python claims:naive -c "import sklearn; print(sklearn.__version__)"
docker run --rm --entrypoint sh claims:naive -c "du -sh /app/* /app/.[!.]* 2>/dev/null; du -sh /app"
```

Record size, build time (the `real` line), context size, user,
scikit-learn version, and **what is in `/app`**. Put all of it in
`reports/lab09/images.txt`.

> The reference: **2.57 GB**, 87 s, root, scikit-learn 1.9.1 **by luck** (it
> is unpinned, and today's newest happens to match the pickle), and `/app`
> contains the git history, the DVC cache and **the claims data**. Look at
> yours and decide what worries you most.

**2.2 — `B2`. Your image.** Write `labs/lab09/Dockerfile` and
`labs/lab09/Dockerfile.dockerignore` (CODE_GUIDE §5, CONCEPTS "Multi-stage
builds" and "The dependency groups"). Then:

```bash
time docker build --no-cache --progress=plain -f labs/lab09/Dockerfile -t claims:lab09 . 2>&1 | tee /tmp/slim.log | tail -3
grep "transferring context" /tmp/slim.log | tail -1
docker image ls claims:lab09
docker run --rm --entrypoint id claims:lab09 -u
```

Append the same measurements to `images.txt`.

> **Checkpoint.** Under 800 MB (reference 698 MB), a user that is not `0`, a
> context measured in bytes or kilobytes (reference 320 B).

> ⚠️ `"/artifacts/bundle": not found` means your allowlist does not admit it.
> The pattern for a folder's contents is `!artifacts/bundle/**`.

**2.3 — `B3`. Run it, and test it from outside.**

```bash
docker run -d --name claims -p 18001:8000 claims:lab09
docker ps --filter name=claims          # wait for (healthy) -- about 5 s
curl -s http://host.docker.internal:18001/ready; echo
BASE_URL=http://host.docker.internal:18001 pytest -q labs/lab09/test_contract.py | tee reports/lab09/contract_container.txt
docker stats --no-stream claims
```

> **Checkpoint.** `(healthy)` in `docker ps`, and 15 / 15 **against the
> container**. Log the time.

**2.4 — `B4`. Cold start.** It needs port 18001 free, so stop the running one
first:

```bash
docker rm -f claims
python labs/lab09/cold_start.py --image claims:lab09 --runs 3 --wait-healthy | tee reports/lab09/cold_start.txt
docker run -d --name claims -p 18001:8000 claims:lab09     # back up for Part C
```

> Reference: ready in **1.2–1.6 s** (6 runs), of which the model load is 0.45–0.54 s;
> healthy at 5.5 s.

**2.5 — `B5`.** The comparison table in your notes: naive vs yours, one row per
measurement. For the size, say **which decision bought how much**. `docker
history claims:naive` and `docker history claims:lab09` show the size of
every layer.

> **Done when:** `images.txt`, `contract_container.txt`, `cold_start.txt`
> saved, and the table in your notes.

---

# 3 · Part C — load — 35 min

**Why.** "Is it fast?" has no answer. "How many claims a second, at what p95,
with how many clients, against how much real traffic?" does.

**3.1 — `C1`.** Against the container, 15 s each. **Close anything heavy on
your laptop first.** Keep everything:

```bash
for c in 1 8 32; do python labs/lab09/load.py --concurrency $c; done | tee reports/lab09/load.txt
python labs/lab09/load.py --batch 10 --concurrency 4 | tee -a reports/lab09/load.txt
python labs/lab09/load.py --batch 50 --concurrency 4 | tee -a reports/lab09/load.txt
```

> Reference: 60.8 → 81.3 → 114.1 claims/s as concurrency goes 1 → 8 → 32, with
> p95 29 → 114 → 332 ms. Batch 50: **2,987 claims/s** at p95 74 ms. Yours will
> differ with your laptop. The *shape* should not.

**3.2 — `C2`. The knee.** Where does throughput stop rising while latency
keeps climbing? Check Little's law on your own numbers: concurrency ≈
throughput (requests/s) × mean latency (s). Does it hold?

**3.3 — `C3`. Batching.** More than 20× the throughput *and* a lower p95 than
32 single-request clients. Explain it in terms of what a request costs.

**3.4 — `C4`. The real workload.** 2,000 claims a day → claims per second?
How long does your service take to clear a whole day's claims one at a time?
Write the sentence that tells your manager where the next week of engineering
should and should not go.

> **Done when:** `load.txt` saved and four answers in your notes.

---

# 4 · Part D — another laptop — 15 min

**Why.** Lab 8 proved a teammate gets the same model. Now: the same *service*.

**4.1** Driver commits and pushes (**on the laptop**: `git push`). A teammate
who has not driven today, **on their laptop**: `git pull`. Then inside their
container:

```bash
dvc repro
docker build -f labs/lab09/Dockerfile -t claims:lab09 .
docker run -d --name claims-b -p 18002:8000 claims:lab09
BASE_URL=http://host.docker.internal:18002 pytest -q labs/lab09/test_contract.py
curl -s http://host.docker.internal:18002/metadata | tee reports/lab09/teammate.txt
docker image ls claims:lab09 --format '{{.ID}}' >> reports/lab09/teammate.txt
```

**4.2 — `D2`.** Compare the teammate's `/metadata` and image ID with the
driver's (`curl -s http://host.docker.internal:18001/metadata`,
`docker image ls claims:lab09 --format '{{.ID}}'`).

> The reference: **same fingerprint** (`f39f014c…`), contract 15 / 15, different
> image. Explain both halves (CONCEPTS "Rebuilt image vs same model").

---

# 5 · Show & tell — three teams, 4 minutes each

1. Your naive vs slim table, and which decision bought the most (1 min)
2. Your load table, and where the knee is (1 min)
3. The C4 sentence to your manager (1 min)
4. **The one result that surprised you** (1 min)

**Before you leave:** `docker rm -f claims claims-b` so nothing keeps running
on your laptop.

---

## Deliverables checklist

- [ ] `labs/lab09/app.py`, `labs/lab09/Dockerfile`, `labs/lab09/Dockerfile.dockerignore`
- [ ] `dvc.yaml` with three stages, `dvc.lock` committed, `dvc push` done
- [ ] `reports/lab09/`: `contract_inprocess.txt`, `contract_container.txt`,
      `images.txt`, `cold_start.txt`, `load.txt`, `teammate.txt`,
      `docs_422.png`, `timelog.md`
- [ ] `reports/lab09/report.md` (at most three pages) and `CONTRIBUTIONS.md`
- [ ] `git tag lab09 && git push --tags` (on your laptop)

---

## If something goes wrong

| Symptom | Cause |
|---|---|
| `NotImplementedError: Part A` in a test | That endpoint is still the starter's |
| Valid claims get a 422 | Your `Claim` is missing a field from `FIELDS`, or a `Literal` lacks a value that occurs in the data |
| `assessor_note_length` gets a 200 | Pydantic's default ignores unknown fields. `ConfigDict(extra="forbid")` |
| `PydanticUserError: ... not fully defined` | `from __future__ import annotations` in `app.py`. Remove it |
| `"/artifacts/bundle": not found` during build | Your allowlist does not admit it (`!artifacts/bundle/**`), or `dvc repro` has not built it |
| `uv: not found` during build | `uv` is not in `python:3.12-slim`. `COPY --from=ghcr.io/astral-sh/uv:0.7.15 /uv /usr/local/bin/uv` |
| `ModuleNotFoundError` when the container starts | Your sync flags excluded a serving dependency, or `PATH` does not include the venv's `bin` |
| Container starts, then exits | `docker logs claims`. Usually `MODEL_DIR` points where the bundle is not |
| `curl localhost:18001` refused, inside the course container | Correct behaviour. Use `host.docker.internal:18001` |
| `docker ps` shows `unhealthy` | The `HEALTHCHECK` command fails inside the image, e.g. it uses `curl`, which slim does not have |
| `Bind for 0.0.0.0:18001 failed: port is already allocated` | An old container still holds it: `docker ps`, then `docker rm -f <name>` |
| `cold_start.py`: "Something is already answering on port 18001" | Same: stop your running `claims` container first (step 2.4) |
| Load test shows errors | `docker logs claims`. If they are 422s, a payload changed; if connection errors, the container died |
| Contract passes in-process, fails against the container | The image has an old `app.py`: you edited after building. Rebuild |

**Stuck for more than ten minutes? Ask.**

---

## The sentence to leave with

> ### A service is a promise about what it accepts, how fast it answers, and which model it is running.
