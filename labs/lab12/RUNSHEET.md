# Lab 12 — Runsheet

**Follow this top to bottom.**

| | |
|---|---|
| [`OVERVIEW.md`](OVERVIEW.md) | **why**: read before the lab |
| [`README.md`](README.md) | **the brief**: targets, deliverables, rubric |
| [`CONCEPTS.md`](CONCEPTS.md) | **the reference** |
| [`CODE_GUIDE.md`](CODE_GUIDE.md) | **the code**: provided vs yours |
| this file | **the actions** |

Every command runs **inside the course container**, in `/workspace`, unless it
says *on your laptop*. `git push` is always *on your laptop* (that is where your
GitHub credentials are). Roles as before, rotated every part. Coding agents are
allowed: the skeptic keeps `reports/lab12/agent_log.md`.

---

## The lab in one line

> Nothing reaches production except through the pipeline, and the pipeline has
> to prove, by failing, that it would have stopped you.

---

## Before you sit down

- [ ] `START_HERE_LAB12.md` done: Lab 12 zip unpacked and pushed, the team repo
      is **private**, the runner **downloaded** on the production laptop
- [ ] You have decided **which laptop is production**. It stays on, plugged in
      and awake for three hours
- [ ] Your Lab 11 state is green: `dvc repro` runs nothing, `test_no_skew.py` 4/4
- [ ] OVERVIEW read; T7 §1–§2 skimmed

> ⚠️ **The one that will bite you.** The runner lives in the production
> laptop's course container. `make down`, `make up`, a restart or a sleeping
> laptop stops it, and every job then waits in *Queued* forever. If a run sits
> in Queued, look at the runner terminal first.

---

# 0 · Setup — 20 min

**0.1 — Production up.** On the **production laptop**:

```bash
mkdir -p reports/lab12
python labs/lab12/deploy.py up
```

> **Checkpoint.** `up: registry localhost:18050, router localhost:18080`. On
> your laptop, <http://localhost:18080> answers `no release yet`.

**0.2 — The runner.** On GitHub: the team repo → **Settings → Actions →
Runners → New self-hosted runner**. Ignore the commands GitHub shows. Copy only
the **token** from its `./config.sh` line (it expires in an hour). Then, on the
production laptop:

```bash
bash labs/lab12/runner.sh register https://github.com/<org>/<team-repo> <token>
```

Open a **second terminal** (`make shell`) and leave this running all lab:

```bash
bash labs/lab12/runner.sh run          # "Listening for Jobs"
```

> **Checkpoint.** GitHub → Settings → Actions → Runners: `aip2-…` **Idle**, with
> the labels `self-hosted`, `Linux`, `ARM64` or `X64`, and `aip2`.

**0.3 — Pin the lint rules.** ruff's own defaults changed between versions: the
reference found **45** findings in the course's code under ruff 0.16's defaults,
none of them bugs. Choose the rules on purpose. Add this to the end of
`pyproject.toml`:

```toml
[tool.ruff.lint]
# Pinned on purpose: a ruff upgrade must not turn CI red by itself.
select = ["E4", "E7", "E9", "F"]
```

```bash
ruff check labs/          # All checks passed!  (fix anything it finds; it is yours)
```

> **Done when:** runner Idle, production answering, lint clean.

---

# 1 · Part A — the pipeline — 45 min

**Why.** A pipeline you have not seen go green cannot tell you anything when it
goes red.

**1.1** Start from the template:

```bash
mkdir -p .github/workflows && cp labs/lab12/ci.template.yml .github/workflows/ci.yml
```

**1.2 — `A1`. The `reproduce` job.** CONCEPTS "CI builds the model". Four steps:
pull only `data/claims/claims.parquet`, `dvc repro --force`,
`python labs/lab12/same_model.py`, `dvc push`. Then change `test` to
`needs: reproduce`.

**1.3 — `A1`. `eval-gate`, `image`, `deploy`.** The comments in the template say
what each must do. Two decisions are yours: how `image` gets the tag from
`$GITHUB_SHA`, and how you make sure the registry exists before the first push.
The syntax the template tells you to "look up" (`if:`, `github.ref`, job-level
`concurrency`, `${{ github.sha }}`) is in
[`docs/toolkit/yaml-and-github-actions.md`](../../docs/toolkit/yaml-and-github-actions.md);
`docker tag` and `docker push` to a local registry are in
[`docs/toolkit/docker-compose-make.md`](../../docs/toolkit/docker-compose-make.md).

**1.4 — Check the YAML parses before every push.** GitHub reports a YAML error
as a failed run with no jobs and no detail.

```bash
python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml')); print('yaml ok')"
```

**1.5 — `A2`. The gate.** See what the gate can check, then write `gate.yaml`:

```bash
python labs/lab12/gate.py        # refuses: gate.yaml is empty (exit 2) -- by design
```

The file lists every metric. Each bound needs a comment naming its source:
Lab 8, Lab 11, your own run. Then `python labs/lab12/gate.py` must pass on
your current model.

**1.6 — `A3`. The first run.** Commit, then **on your laptop**: `git push`.
Watch the **Actions** tab.

> **Checkpoint.** Six green jobs. The reference: lint 13 s, reproduce 25 s,
> test 16 s, gate 13 s, image 17 s, deploy 19 s; **2–5 minutes** in all,
> depending on how long GitHub waits between jobs. The deploy log ends with
> `released localhost:18050/claims-triage:<sha> … (first release, no canary)`.
> On your laptop, <http://localhost:18080/ready> names your model.

> If the first run fails at the image push with `connection refused` to
> `localhost:18050`, your pipeline pushed before anything started the
> registry. Fix the pipeline, not the laptop.

Screenshot the run → `reports/lab12/first_green.png`.

> **Done when:** a green run, a release, and a `gate.yaml` you can defend line by line.

---

# 2 · Part B — red builds — 30 min

**Why.** Each stage exists to catch something. Prove it.

For each of the four: make the change, commit, push, and record in
`reports/lab12/red_builds.md` **what you changed, the stage that went red, its
message, and push → red time**. Then put it right before the next one.

| Stage | A regression it exists to catch | Reference |
|---|---|---|
| `lint` | an unused import in `labs/lab11/app.py` | red in **18 s** |
| `reproduce` | change a hyperparameter in `params.yaml`, commit **without** `dvc repro` | red in **49 s**: `DIFFERENT … run dvc repro` |
| `test` | make the window in `features.py` centred again (Lab 11's red demo 2) | red in **41 s**: 2 of 22 failed |
| `eval-gate` | a model that is worse but passes every test (`dvc repro` it properly) | red in **2 m 17 s** |

> **For the gate regression**, the reference used `learning_rate: 0.5`. It
> scored AUC 0.891 against 0.916. It also cost **₹492 a claim**, cheaper than
> the honest model's ₹498. Look at which of your bounds caught it (B2).

> **Putting it right.** `git log --oneline` to find the commit, then
> `git revert --no-edit <sha>` (on your laptop, or in the container), then push.
> `--no-edit` matters: without it git opens an editor, and the container has
> none (`error: Terminal is dumb, but EDITOR unset`). For the two model changes, `dvc repro` after the
> revert so your laptop's artefacts match again.

> **Done when:** four stages, four red builds, four times, and `main` green again.

---

# 3 · Part C — the canary — 50 min

**Why.** Some regressions exist only in the running system: a slow image, a
missing environment variable, stale data on a volume. No test sees them. A
canary does, if you judge it against the right thing.

**3.1 — `C1`. The noise.** Nothing is different, so everything you see is
noise. Use the **current** image as a candidate:

```bash
python labs/lab12/deploy.py status               # the stable image name
python labs/lab12/deploy.py trial <that image> --runs 5 | tee reports/lab12/noise.txt
```

Tabulate p95 per run for `stable`, `baseline` and `canary`. Then answer: why is
stable's p95 about twice the others, when all three run the same image?

> **Checkpoint.** Reference, 12 runs: canary/baseline 0.60–2.31 (median 0.99);
> canary/**stable** 0.37–0.89. Compared with stable, an identical canary looks
> twice as fast.

**3.2 — `C2`. `judge()`.** In `labs/lab12/canary_check.py`. Four decisions, each
justified from 3.1 in a comment (CODE_GUIDE §4):

- too few requests to judge at all
- errors: how many, compared with what
- latency: what ratio (and what slack) against the **baseline**
- fidelity: what the re-scoring must show

Commit and push. The release (same model, new tag) must be **promoted**. If your
own judge rolls back a release identical to production, it is tighter than the
noise.

**3.3 — `C3`. The regression only the canary sees.** Remove
`OMP_NUM_THREADS=1` from the `ENV` line of `labs/lab11/Dockerfile`, commit,
push. Watch `lint → … → image` go green and `deploy` go red.

> **Checkpoint.** Reference: canary p95 **55.6 ms** against baseline **11.1
> ms**, `ROLL BACK`, `rollback done in 0.8s`. Production never served the slow
> image to more than 10% of requests, for about 4 seconds. Copy the deploy
> job's log → `reports/lab12/canary_caught.txt`.

**3.4 — `C4`. A good release.** Revert 3.3 and push. The canary must promote
it. Copy the log → `reports/lab12/promoted.txt`.

> **Done when:** noise tabulated, `judge()` defended, one release refused, one promoted.

---

# 4 · Part D — the rollback drill — 20 min

**Why.** A rollback you have never timed is a hope.

**4.1 — `D1`.** Production now serves your latest release, with the one before
kept **stopped** (`deploy.py status`: `previous`).

```bash
curl -s http://host.docker.internal:18080/ready ; echo
time python labs/lab12/deploy.py rollback | tee reports/lab12/rollback.txt
curl -s http://host.docker.internal:18080/ready ; echo
```

> **Checkpoint.** Reference **6.3–6.7 s**: start the stopped container, wait for
> healthy, switch the router, stop the other.

**4.2 — `D2`.** `main` still holds the release you just rolled back, so the next
push would ship it again. Undo it the other way: `git revert --no-edit <sha>` (the release commit, from
`git log --oneline`; after the Part B reverts it may not be `HEAD`), push, and
time push → promoted from the Actions tab → `reports/lab12/revert.txt`.
Reference: **2 m 10 s**.

**4.3 — `D3`.** Requests lost during a switch. In one terminal:

```bash
python labs/lab11/load.py --url http://host.docker.internal:18080 --concurrency 8 --seconds 60 \
  | tee reports/lab12/load_during_release.txt
```

In another, within that minute: `deploy.py rollback`, then `deploy.py rollback`
again (it swaps back). How many errors? Look for them in the router's log
(`docker logs aip2-prod-router 2>/dev/null | awk '$2 ~ /^(stable|baseline|canary)$/ && $3 != 200'`). Are they there?
(CONCEPTS "Zero downtime is not zero dropped".)

> **Done when:** both ways back timed, and the lost requests counted and explained.

---

# 5 · Show & tell — 15 min

Three teams, drawn at random, three minutes each: your gate's bounds and their
sources, the canary rule and the noise behind it, rollback vs revert in seconds.

---

## Deliverables checklist

- [ ] `.github/workflows/ci.yml`, `labs/lab12/gate.yaml`, `labs/lab12/canary_check.py`, `pyproject.toml`
- [ ] `reports/lab12/`: `first_green.png`, `red_builds.md`, `noise.txt`,
      `canary_caught.txt`, `promoted.txt`, `rollback.txt`, `revert.txt`,
      `load_during_release.txt`, `agent_log.md`, `report.md`, `CONTRIBUTIONS.md`
- [ ] `main` green; tagged `lab12` and pushed (`git tag lab12 && git push --tags`)
- [ ] Runner stopped (Ctrl-C) at the end. **Leave it registered**: Lab 13 uses it

---

## If something goes wrong

| Symptom | Cause and fix |
|---|---|
| Run stays **Queued** | The runner is not running (restart `runner.sh run`), or the job asks for labels it lacks (`runs-on: [self-hosted, aip2]`) |
| Failed run, **no jobs**, "workflow file issue" | YAML that does not parse. Commonly a `: ` inside an unquoted name. Run the 1.4 check |
| `test` fails: "job depends on unknown job" | `needs:` names a job that does not exist yet |
| Image push: `connection refused` `localhost:18050` | The registry is not running. `deploy.py up`, and put it in the pipeline |
| `reproduce`: `dvc pull` fails for `claims.parquet` | This laptop's `.dvcstore` lacks the raw data: `dvc push` once, on the production laptop |
| `reproduce`: `DIFFERENT` | Code or params were committed without `dvc repro`. Run it, commit `dvc.lock` and `metrics.json` |
| `deploy`: "never became healthy" | Read the logs it prints. No HEALTHCHECK in the image? A crash at start? |
| `deploy`: "a canary is already running" | A previous release died half-way: `deploy.py rollback` |
| Canary: "only N canary requests" | Too little traffic for your minimum: raise `--requests` in the deploy step |
| Every release rolls back, even identical ones | Your judge is tighter than the noise, or compares with stable: redo 3.1 |
| `pytest` prints a `StarletteDeprecationWarning` | Harmless (the test client's httpx) |
| Port 18080 or 18050 in use | Another project on your laptop. Stop it, or change the ports in `deploy.py` and say so |
| `runner.sh register`: token rejected | Tokens expire after an hour and work once. Get a new one |
| No *Settings → Actions → Runners* page | Only the repository's owner (admin) sees it. The owner gets the token, or makes the production-laptop teammate an admin (an organisation repo allows that; a personal one does not) |

---

## The sentence to leave with

> **A pipeline earns trust by failing, a canary by being judged against the
> right thing, and a rollback by being timed before it is needed.**
