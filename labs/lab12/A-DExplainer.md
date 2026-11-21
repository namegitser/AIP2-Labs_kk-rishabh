# Lab 12, part by part: what · why · how · production

## Lab 12 in one paragraph
Lab 12 automated the route from `git push` to production, so no check depends on
someone remembering to run it. Every push now goes through a GitHub Actions
pipeline running on a self-hosted runner on our production laptop (so the data
never leaves it), in six jobs: **lint** (code style and mistakes), **reproduce**
(pull only the raw data, rebuild the model, and check its fingerprint matches the
committed one, because CI never trusts an uploaded model), **test** (the 22
contract and skew tests), **eval-gate** (`gate.yaml`: AUC between 0.905 and 0.95,
cost ≤ ₹500 a claim, ≤ 10 bad claims paid), **image** (built and tagged with the
commit SHA) and **deploy** (a canary release). We proved each stage works by
pushing four deliberate regressions, each caught at a different stage: an unused
import (lint, 21 s), a hyperparameter changed without rebuilding the model
(reproduce, 49 s), the future-looking feature window again (test, 38 s), and
`learning_rate: 0.5` (eval-gate, 2 m 12 s), which passed every test and was even
*cheaper* but had AUC 0.8924, so only the AUC floor stopped it. Each release
first gets 10% of traffic and is compared with a freshly started copy of the old
version (the **baseline**) getting the same 10%, not with stable, which carries
80% of the traffic and was ~4.5× slower from queueing alone. The canary's rules
were set from five noise runs (same image: canary/baseline latency ratio
0.87–1.70); a release rolls back on fewer than 20 requests, any error, p95 above
~2.2× the baseline's, or a model version or scores that differ from what CI
evaluated. A release with an artificial 0.6 s delay passed every CI stage, but
its canary p95 was 701 ms against the baseline's 106 ms, and it was rolled back
automatically in 1.7 s; a good release was promoted. Finally, `deploy.py
rollback` restored production in **8.1 s**, while a `git revert` through the full
pipeline took **3 m 12 s**, and two rollbacks under 8-client load failed 0 of
1,267 requests. The rule: **roll back first under pressure, then revert in git**
so the next push does not ship the bad change again. A pipeline earns trust by
failing, a canary by being judged against the right thing, and a rollback by
being timed before it is needed.

This file walks Lab 12 ("Ship It Continuously") from setup to Part D. For each
part it covers **what** the lab asks, **why** it matters, **how** it works (down
to the YAML and the judge's rules), what **we** measured, and **how the same
thing is done in industry**.

Sources: `OVERVIEW.md`, `README.md`, `CONCEPTS.md`, `CODE_GUIDE.md`,
`RUNSHEET.md`, `START_HERE_LAB12.md`, the provided code in `labs/lab12/`, our
`.github/workflows/ci.yml`, `gate.yaml`, `judge()`, and our evidence in
`reports/lab12/`.

**Numbers.** "Ours" means measured by our team and saved in `reports/lab12/`.
"Reference" means the course's reference solution (README targets, an Apple M4
Max laptop). The two are never mixed in one claim. Our laptop (WSL) is much
slower in absolute latency, so compare **ratios**, not milliseconds.

| Part | One line | Status (20 Nov 2026) |
|---|---|---|
| Setup | production laptop, registry + router, runner, pinned lint rules | done: runner `aip2-dc6d3e34832d` online; ruff rules pinned |
| **A** | the six-job pipeline, the eval gate, a first green run with a release | done: `first_green.png`; gate with 4 bounds |
| **B** | four red builds, each stopped by a different stage | done: lint 21 s · reproduce 49 s · test 38 s · eval-gate 2 m 12 s |
| **C** | measure canary noise, write `judge()`, catch what CI cannot, promote a good release | done: noise 5 runs; slow image rolled back in 1.7 s; good release promoted |
| **D** | time rollback vs revert; count lost requests under load | done: 8.1 s vs 3 m 12 s; 0 errors in 1,267 requests |

---

## 0 · The big picture in five sentences

1. Until Lab 11, "deploying" meant a person typing `docker run` on the day they
   remembered, from whatever was on their laptop. Every failure we met (the
   leak, the unseeded model, the missing dependency, the skew) was caught only
   because someone **remembered** to run a check.
2. **Continuous integration (CI)** takes away the remembering: every push runs
   every check, the same way, and a red build blocks the release.
3. **Continuous delivery (CD)** takes away the courage: releases are small,
   frequent and **reversible**, so no single release is a big event.
4. For a model there are two more checks code tests cannot do: an **evaluation
   gate** (is the model still worth deploying?) and a **canary** (does the
   running system behave like the thing we tested?).
5. Each check earns trust only by **failing on purpose**, and the way back
   (rollback) earns trust only by being **timed before it is needed**.

```
 git push ──► GitHub (orchestrator: which job, when, logs)
                 │  hands jobs to
                 ▼
 production laptop ── course container ── runner [self-hosted, aip2]
   lint ─► reproduce ─► test ─► eval-gate ─► image ─► deploy
   ruff    dvc pull raw   pytest   gate.py     build +     deploy.py release
           dvc repro      22 tests gate.yaml   push to     canary 10% / baseline 10% / stable 80%
           same_model.py                       :18050      canary_check.py → judge() → PROMOTE / ROLL BACK
                                    (image and deploy: main branch only)
```

---

## Setup · production, the runner, and pinned lint rules

### What
- Make the team repo **private** (a self-hosted runner on a public repo runs
  strangers' code on your laptop).
- Choose **one production laptop**. It hosts the runner, the image registry
  (`localhost:18050`) and the router (nginx, `localhost:18080`).
- `deploy.py up` starts registry and router; `runner.sh install / register / run`
  installs GitHub's runner (sha256-checked), registers it with label `aip2`,
  and leaves it listening.
- Pin the lint rules in `pyproject.toml`: `select = ["E4", "E7", "E9", "F"]`.

### Why
- **GitHub Actions is two things**: an *orchestrator* on GitHub (decides which
  job runs when, keeps logs) and *runners* that execute the jobs. Our runner is
  on our laptop because:
  - **the data never leaves the laptop** (GitHub's machines would need it uploaded),
  - the environment is the course container, **identical** to our dev setup,
  - "deploy" means the laptop's Docker, which GitHub's machines cannot reach,
  - it is free.
- **The risk is ours**: the runner executes whatever the workflow file says,
  with Docker access, which is effectively root on the machine. On a public repo,
  any pull request is a program that runs on our laptop.
- **Pinned lint rules**: ruff's defaults change between versions (the reference
  found 45 new findings, none of them bugs, under a newer default set). If the
  rules float, **a tool upgrade can turn CI red by itself**, and the team
  learns to ignore red. Choose the rules on purpose, in the repo.

### How (ours)
- Runner `aip2-dc6d3e34832d`, runner version 2.338.2 (from the deploy logs),
  labels `self-hosted` + `aip2`.
- `pyproject.toml` ends with the pinned `[tool.ruff.lint]` block.
- Gotcha from the runsheet: `make down`, a restart or a sleeping laptop stops
  the runner, and jobs then sit in **Queued** forever. Check the runner terminal
  first.

### In production
- **GitHub-hosted runners** for most CI; **self-hosted** only when you need
  data locality, special hardware (GPUs) or network access. Industry runs them
  as **ephemeral** runners (one job, then destroyed), often autoscaled on
  Kubernetes (actions-runner-controller), so one job cannot poison the next.
- Self-hosted runners are kept off public repositories, or PRs from forks need
  manual approval before they run.
- Lint and formatter versions are **pinned** (lockfile, pre-commit config) and
  upgraded deliberately in their own PR.

---

## Part A · The pipeline (A1–A3)

### What
- **A1.** Finish `.github/workflows/ci.yml`: `lint` and `test` are given; write
  `reproduce`, `eval-gate`, `image`, `deploy`.
- **A2.** `labs/lab12/gate.yaml`: at least three bounds, each with the
  measurement it came from.
- **A3.** Push, get a fully green run including the first release, and
  screenshot it.

### Why: each job, and why it runs where it does
The order is **cheapest and most likely to fail first**, so a broken change is
rejected in seconds, before we spend compute rebuilding a model.

| Job | Checks | Why here |
|---|---|---|
| `lint` | static code checks (ruff) | seconds, no data; catches typos and dead imports first |
| `reproduce` | pulls **only raw data**, `dvc repro --force`, `same_model.py` compares the fresh prediction fingerprint with the committed `metrics.json`, then `dvc push` | CI **builds** the model; it never trusts an uploaded one |
| `test` | contract v2 (18) + skew guards (4) = 22 tests | needs the artefacts `reproduce` built |
| `eval-gate` | `gate.py` checks the model's metrics against `gate.yaml` | the model can pass every test and still be worse |
| `image` | builds `labs/lab11/Dockerfile`, tags it with the **commit SHA**, pushes to the registry | only after everything is proven; `main` only |
| `deploy` | `deploy.py release`: canary + baseline + judge, promote or roll back | `main` only; serialised with `concurrency: production-deploy` |

**Why "CI builds the model" matters** (two reasons):
1. **Technical**: each laptop has its own DVC store. The runner sees only the
   production laptop's `.dvcstore`. A model a teammate built and pushed to their
   own store does not exist for CI. Rebuilding makes that irrelevant.
2. **Principle**: *a binary is a claim; a build is evidence.* If CI deploys
   what a person uploaded, CI is testing that person's laptop. Lab 8's "clean
   clone gives the same model" check now runs **on every push**.

`same_model.py` compares **only the fingerprint** (sha256 of all predictions),
not the whole `metrics.json`, because `metrics.json` also records the machine,
and a teammate on another CPU builds the same model.

### How: our `ci.yml` (the four jobs we wrote)

```yaml
reproduce:                               # needs: lint
  - dvc pull data/claims/claims.parquet.dvc   # ONLY the raw data
  - dvc repro --force                         # rebuild everything from code
  - python labs/lab12/same_model.py           # is it the model the commit claims?
  - dvc push                                  # publish CI's build for later jobs
eval-gate:                               # needs: test
  - dvc pull && python labs/lab12/gate.py
image:                                   # needs: eval-gate; if: github.ref == 'refs/heads/main'
  - python labs/lab12/deploy.py up            # the registry must exist BEFORE the first push
  - SHA12=$(echo "${{ github.sha }}" | cut -c1-12)
  - docker build -f labs/lab11/Dockerfile -t "$IMAGE:$SHA12" . && docker push "$IMAGE:$SHA12"
deploy:                                  # needs: image; main only
  concurrency: { group: production-deploy, cancel-in-progress: false }
  - dvc pull; deploy.py up; deploy.py history; deploy.py release "$IMAGE:$SHA12"
```

Design decisions worth defending:
- **`deploy.py up` inside the pipeline**: the README warns the first run fails at
  `docker push` with *connection refused* because nothing started the registry.
  "The fix belongs in the pipeline, not in your memory."
- **`if: github.ref == 'refs/heads/main'`**: pull requests get lint → gate
  (feedback), but only `main` builds images and touches production.
- **Two `concurrency` levels**: the workflow-level group (`ci-${{ github.ref }}`)
  queues a second push behind the first; the deploy-level group means two
  releases can never fight over the router.
- **Image tag = commit SHA** (12 chars). Never `latest`: `latest` names a
  different build tomorrow, so you cannot roll back to it, audit it, or say what
  is running. The deploy step **pulls** what CI pushed and never rebuilds, so
  what was tested is what runs.
- **YAML gotcha**: a `: ` inside an unquoted step name breaks parsing, and
  GitHub shows only "workflow file issue". Check before pushing:
  `python -c "import yaml; yaml.safe_load(open('.github/workflows/ci.yml'))"`.

### How: the eval gate (A2)
A test says the code does what it says. A gate says **the model is still worth
deploying**. Three questions, three kinds of bound:

| Question | Our bound (`gate.yaml`) | Source (from the file) |
|---|---|---|
| Still good at ranking? | `holdout_auc ≥ 0.905` | Lab 11 retrained AUC 0.9138; ≈ 0.009 headroom |
| Suspiciously good? | `holdout_auc ≤ 0.950` | Lab 8's leaky model scored 0.997 |
| Still worth having? | `cost_per_claim_inr ≤ 500` | reviewing everything costs ₹500; our model ₹492 |
| Still safe? (our extra) | `bad_claims_paid ≤ 10` | 2 bad claims paid on the holdout at threshold 0.017 |

**Where a bound comes from**: a measurement, never a wish. A bound set at
today's value fails on noise; one set far below never fires. The course rule is
about **one standard error of headroom**, and the source is written next to
the bound, because in six months nobody remembers why it is 0.905.

> ⚠️ **Inconsistency to fix in `reports/lab12/report.md`.** Its gate table says
> the cost source is "₹458.10/claim" and the bad-claims source is "6 missed
> fraudulent claims". `gate.yaml` and the Lab 11 operating point say **₹492** and
> **2**. The report also cites an AUC 95% CI [0.908, 0.920] that no evidence file
> contains. Either add the measurement or remove the number.

**Critique of our gate (good for the report):**
- `cost ≤ 500` against a model at ₹492 is a **₹8 margin** on a cost that Lab 11's
  bootstrap put at ₹466–528 (95%). The bound will pass or fail on noise. A more
  honest bound would use the bootstrap (for example, "the upper 95% bound must
  be below ₹500", which today's model would fail: that is the honest Lab 11
  result).
- **A regression the gate would still pass**: anything about the *running*
  system (latency, a missing env var, stale data on a volume), a fairness gap
  between languages (no bound looks at subgroups: Lab 13 finds one), or a model
  whose ranking is fine but whose **calibration** is off at the threshold.

### Ours (A3)
- First green run with release: `reports/lab12/first_green.png`; the agent log
  records it as green in **5 m 32 s** (reference 1 m 59 s to 4 m 30 s; GitHub's
  job dispatch varies).
- Job times from a later full run (the revert, `revert.txt`): lint 29 s,
  reproduce 29 s, test 24 s, eval-gate 15 s, image 17 s, deploy 57 s.

### In production
- **CI/CD platforms**: GitHub Actions, GitLab CI, Jenkins, CircleCI, Buildkite;
  ML-specific: Kubeflow / Vertex AI / SageMaker Pipelines, CML (DVC's CI tool).
- **Branch protection + required status checks**: `main` cannot be merged into
  unless named jobs are green. That turns the pipeline from advice into a rule
  (Stretch 2).
- **Model validation gates**: TFX's *Evaluator* "blesses" a model only if it
  beats thresholds **and** the current production model; SageMaker Model
  Registry and MLflow use approval stages (`Staging → Production`). Gates often
  compare **candidate vs champion**, not just absolute bounds.
- **Supply-chain security**: images referenced by **digest** (`@sha256:…`) as
  well as tag, signed (cosign/Sigstore), with an SBOM and build provenance
  (SLSA). Registries: ECR, GCR/Artifact Registry, GHCR, Harbor.
- **DORA metrics**: the industry measures delivery by deployment frequency, lead
  time for changes, change failure rate and **time to restore**. This lab
  measures the last two directly.

---

## Part B · Red builds (B1–B2)

### What
Commit four regressions, one at a time, each designed so that a **different**
stage goes red (and no earlier one). Record the change, the stage, its message,
and push → red time. Put each right before the next.

### Why
**A check is only proven by watching it fail** (Lab 11's rule, now for the
pipeline). A stage that has never gone red has not been shown to catch
anything. And each regression must stop at **its own** stage: if lint caught
everything, the later stages would be untested.

### Ours (`reports/lab12/red_builds.md`)

| # | Regression | Stage red | Message | Push → red | Reference |
|---|---|---|---|---|---|
| 1 | unused `import math` in `labs/lab11/app.py` | `lint` | `F401 math imported but unused` | **21 s** | 18 s |
| 2 | `learning_rate 0.08 → 0.09` committed **without** `dvc repro` | `reproduce` | `DIFFERENT: the committed metrics describe a model this commit does not build` | **49 s** | 49 s |
| 3 | centred window (±45 days) in `features.py`, with `dvc repro` | `test` | 3 failed, 19 passed (no-future guard: 93 of 500 values change; end-to-end: 37 of 300 disagree) | **38 s** | 41 s |
| 4 | `learning_rate: 0.5`, retrained properly | `eval-gate` | `holdout_auc 0.8924 < 0.905 FAIL` | **2 m 12 s** | 2 m 17 s |

Each was reverted with `git revert --no-edit <sha>` (without `--no-edit`, git
opens an editor, and the container has none).

**Why each stops where it does:**
- **Red 1** is a code-quality defect. Lint sees it in seconds; nothing
  downstream runs.
- **Red 2** is the "metrics describe a model nobody can build" failure. The code
  is valid, so lint passes; the rebuilt fingerprint differs from the committed
  one, so `reproduce` stops it. Without this check, `main` would claim a model
  its own code cannot produce.
- **Red 3** is Lab 11's skew coming back. It is reproducible (`dvc repro` was
  run), so `reproduce` passes, and the guards catch it. *Note:* in Lab 11 the
  ±90-day centred window failed **exactly one** guard; here the ±45-day window
  failed **three**. The red-build evidence does not explain why guard 2
  (training = online) also failed; worth one sentence of investigation if it is
  discussed.
- **Red 4** is the important one (**B2**): every test passes, because the code is
  correct and there is no leakage, and the model is simply **worse**.

### B2: the regression only the gate sees
`learning_rate: 0.5` converged in 16 iterations. Gate output:

```
holdout_auc          0.8924   min 0.905  max 0.95   FAIL
cost_per_claim_inr 494.3361             max 500.0   pass
bad_claims_paid      0.0000             max 10      pass
```

- The **cost went down**, ₹494 (it is ₹492 in `report.md`; use the raw gate
  output, ₹494.34), and bad claims paid fell to 0, yet the model ranks worse
  (AUC 0.8924 vs 0.9138).
- **A cost-only gate would have shipped it.** Cost at the operating point is
  measured on 3,796 holdout claims with only a handful of bad claims: very noisy.
  AUC uses every claim's ranking and is far more stable. That is why the gate
  has an AUC **floor**, not just a cost ceiling.

### In production
- **Required checks** on pull requests; failing builds are fixed or reverted
  quickly ("keep `main` green").
- **Mutation testing** and **chaos engineering** are the general form of "break
  it on purpose".
- **Fast feedback ordering** is standard: lint/unit tests in seconds, heavier
  integration and model-evaluation jobs later, and expensive jobs (GPU training)
  often only on merge or on a schedule.
- ML teams add **data validation** stages (schema, ranges, distributions; e.g.
  Great Expectations, TFDV) before training, a stage this pipeline does not have.

---

## Part C · The canary (C1–C4)

### What
- **C1.** `deploy.py trial` with the **current** image as candidate, ≥ 5 runs:
  measure the noise when nothing is different.
- **C2.** Write `judge()` in `canary_check.py`: rules on errors, latency and
  fidelity, each justified by the noise.
- **C3.** Ship a release that passes CI but must not reach production; show the
  deploy job red and the automatic rollback.
- **C4.** Ship a good release; show it promoted.

### Why
Some regressions exist **only in the running system**: a slow image, a missing
environment variable, stale data on a volume. No unit test sees them, because
tests run in the dev environment on the dev data. A **canary** sends a small
share of real traffic to the new version and judges it before everyone gets it.

**The deployment strategies:**

| Strategy | What happens | Catches | Costs |
|---|---|---|---|
| Blue/green | two full environments, switch all traffic at once | "does it start" | double capacity; every user at once if wrong |
| **Canary** | small share of real traffic, judged, then all or nothing | runtime regressions on real inputs | a few users see a bad version briefly |
| **Canary + baseline** | old version, freshly started, given the **same** share | the same, compared **fairly** | one more container during the check |
| Shadow | every request also goes to the new version; its answers are discarded | decision differences, claim by claim, at zero user risk | double compute; side effects must be off |

### How: what `deploy.py release` does (CODE_GUIDE §1)
```
pull IMAGE → start it → healthy (Docker HEALTHCHECK, 60 s deadline)?
first release?  → route 100%, done
otherwise       → start BASELINE (the stable image, fresh)
                → route 10% canary / 10% baseline / 80% stable
                → canary_check.py (400 claims, 4 clients, split by X-Pool header)
                → exit 0: route 100% to the new one; STOP (not remove) the old one
                → exit 1: route 100% back to stable; remove canary + baseline; exit 1
```
- State lives in a volume on the router (`/state/deploy.json`), so the CI job
  and a person's terminal see the same truth.
- `route()` writes the nginx config, runs `nginx -t`, then reloads: a broken
  config is refused before it can take the router down.
- `canary_check.py` **re-scores every claim the canary served**, in-process, with
  the same service code, the bundle CI evaluated, and the checkout's history.
  Any difference is the image, the environment or the data, never the model.
  That is Lab 11's skew, checked on the live system (**fidelity**).

### C1: the noise (ours, `noise.txt`, 5 runs, same image in all three pools)

| Run | stable p95 | baseline p95 | canary p95 | canary / baseline | canary / stable |
|---|---|---|---|---|---|
| 1 | 855.3 | 160.7 | 194.5 | 1.21 | 0.23 |
| 2 | 772.2 | 192.9 | 327.5 | 1.70 | 0.42 |
| 3 | 777.7 | 156.6 | 160.2 | 1.02 | 0.21 |
| 4 | 776.6 | 164.7 | 180.6 | 1.10 | 0.23 |
| 5 | 777.6 | 190.6 | 166.1 | 0.87 | 0.21 |
| **range (median)** | 772–855 (777.6) | 157–193 (164.7) | 160–328 (180.6) | **0.87–1.70 (1.10)** | 0.21–0.42 |

(ms. Reference, 12 runs on a much faster laptop: canary/baseline 0.60–2.31, median 0.99.)

**Why stable is the wrong comparison.** All three pools run the *same image*,
yet stable's p95 is ~4.5× the others. Stable gets 80% of the traffic (8× the
canary's), so its single worker **queues**. Latency depends on load (T5 §8).
Compared with stable, an identical canary looks 2–5× *faster*, so a canary that
is 3× slower would still look fine. The **baseline** gets the same share of
traffic as the canary and was started fresh like it: compare like with like.

**Two more things the noise run shows:**
- **Automation rates on ~40 claims are meaningless**: identical pools ranged
  from 0.0% (baseline, run 3) to 14.3% (canary, run 1). Rates on small samples
  cannot be judged; exact re-scoring can.
- **`differ=2–7` on identical canaries.** The fidelity re-score found 2–7 claims
  per run where served ≠ in-process by more than 1e-6, with the *same* image and
  model. Our best explanation, **not verified**: both sides round `p_reject` to
  6 dp, and a last-bit float difference (one request at a time in the service
  vs 400 claims in one batch in-process) can push a value across a rounding
  boundary, giving a difference of exactly 1e-6, which floating point sometimes
  stores as slightly above 1e-6. The promoted release later showed `differ=0`.
  The judge's tolerance (1e-3) absorbs this. Worth checking `max_abs_diff` in
  a trial before relying on the explanation.

### C2: our `judge()` (`labs/lab12/canary_check.py`)

| Rule | Code | Justification | Critique |
|---|---|---|---|
| enough traffic | `canary n ≥ 20`, else fail closed | ~35–45 canary requests per check in the noise run | sound; failing **closed** (roll back) when unsure is the safe default |
| errors | `errors > 0` or `error_rate > baseline's` | 0 errors in every noise run | the second clause is redundant once any error fails; fine |
| latency | `p95 ≤ max(2.2 × baseline, baseline + 15 ms)` | noise ratio 0.87–1.70; 2.2 leaves ~30% headroom | with only 5 runs, the tail is unknown: the reference saw **2.31** in 12 runs, which would roll back an identical release. More runs, or a rule on p50 + p95, would be safer |
| fidelity: version | served `model_version == [local_version]` | the canary must serve what CI evaluated | sound |
| fidelity: scores | `max_abs_diff ≤ 1e-3` | absorbs rounding noise | at threshold **0.017**, a 1e-3 shift is ~6% of the threshold and can **flip decisions** near it. A tighter rule: count claims where served and re-scored **decisions** differ (must be 0), or a tolerance like 1e-5 |

Note: the latency comment in the code cites the reference's 55.6 vs 11.1 ms; our
own C3 numbers (below) are the ones to cite.

### C3: the regression only the canary sees (ours, `canary_caught.txt`)
We injected `time.sleep(0.6)` into the request path of `labs/lab11/app.py`
(commit `9e06560`). The reference instead removed `OMP_NUM_THREADS=1` from the
Dockerfile; both are "CI-green, production-slow".

```
stable   n=314  p95=209.2ms
baseline n=44   p95=105.6ms
canary   n=42   p50=654.3ms p95=701.2ms  differ=0
FAIL  canary p95 too slow: 701.2ms > 232.3ms (baseline: 105.6ms)
verdict: ROLL BACK → router 100% stable → rollback done in 1.7s
```

- lint, reproduce, test, eval-gate and image were all **green**; deploy went red
  (exit 1). Production served the slow version to ~10% of requests for about
  20 seconds.
- **Why no test caught it**: the tests check *what* the service answers, not *how
  fast*. The canary is the first check that measures the running system.
- Note that against **stable** (209.2 ms), a rule like "2 × stable" (418 ms)
  would *still* have caught this one, because a 0.6 s sleep is huge. A subtler
  regression (2–3×) would have passed against stable. The baseline is what makes
  the rule sensitive.

### C4: a good release, promoted (ours, `promoted.txt`)
The revert of C3 (`0a5fdce`): canary p95 175.6 ms vs baseline 187.0 ms,
`differ=0`, `verdict: PROMOTE`, *promoted in 40.7 s; previous kept stopped*.

### In production
- **Progressive delivery tools**: Argo Rollouts, Flagger, Spinnaker; traffic
  splitting by a service mesh (Istio, Linkerd) or the load balancer; feature
  flags (LaunchDarkly, Unleash) for code paths.
- **Automated canary analysis**: Netflix and Google's **Kayenta** compares canary
  vs a fresh **baseline** (exactly this lab's design) using statistical tests
  (Mann–Whitney U) on many metrics, and scores the canary instead of using one
  ratio.
- **Canary steps**: 1% → 5% → 25% → 50% → 100%, with analysis at each step and
  automatic abort.
- **Shadow / mirroring** (Istio traffic mirroring) is common for ML: the new
  model scores live traffic invisibly, and **decisions are compared claim by
  claim** before any user sees it (Stretch 1).
- **ML-specific canary checks**: prediction distribution vs baseline, fraction
  of decisions that change, fidelity to offline scoring, all beyond latency
  and errors.

---

## Part D · The rollback drill (D1–D3)

### What
- **D1.** After a promotion: `deploy.py rollback`, timed, with `/ready` before and
  after proving what is serving.
- **D2.** Undo the same release by `git revert` through CI; time push → promoted.
- **D3.** Under 8-client load, one release and one rollback: count failed
  requests and say what they looked like.

### Why
- **A rollback you have never timed is a hope.** Under pressure, people need a
  procedure that is fast and already proven.
- **Rollback and revert do different jobs.** Rollback fixes **production**;
  revert fixes **`main`**. After a rollback, `main` still holds the bad commit,
  and the next push ships it again.

### How
- `deploy.py rollback`: if a canary is running, drop it. Otherwise **start the
  stopped previous container**, wait for it to be healthy, switch the router,
  stop the current one. Keeping the previous version **stopped rather than
  deleted** is what makes a rollback cost a container start instead of a
  rebuild.
- `git revert --no-edit <sha>` + push: a new commit that undoes the change, then
  the **full pipeline**, including a canary.

### Ours

| | `deploy.py rollback` | `git revert` + CI |
|---|---|---|
| Measured | **8.1 s** (`real 8.3 s`; under load 8.6 s and 8.2 s) | **3 m 12 s** (192 s): lint 29, reproduce 29, test 24, gate 15, image 17, deploy 57 s |
| Reference | 6.3–6.7 s | 2 m 10 s |
| Leaves `main` | still holding the bad change | correct |
| Use it | **first**, under pressure | **always, right after** |

Rollback was ~24× faster. Also compare with the **canary's own rollback in C3:
1.7 s**. That one only re-routes, because stable was still running. The manual
rollback must *start* a stopped container and wait for its health check, which
is where the ~8 s goes.

**D3, requests lost under load** (`load_during_release.txt`): 8 clients, 60 s,
**1,267 requests at 21.1/s, 0 errors**, p95 492 ms, across two back-to-back
rollbacks (8.6 s, 8.2 s); the router log had 0 non-200 lines.

How to read the 0 honestly: the reference lost **1 of 15,892** (a
`RemoteProtocolError`: an old nginx worker closed a kept-alive connection just
as the client sent on it, which never appears in nginx's log because nginx
never received it). At that rate, our 1,267 requests would expect **~0.08**
failures, so 0 is what we should see even if the same race exists. **Zero
downtime is not zero dropped**, and 1,267 requests cannot show the difference.
The fix is on the client: a single retry of a request that is **safe to repeat**.
Scoring a claim is idempotent; paying one is not.

> ⚠️ Our `report.md` says 0 drops happened *because* nginx drains connections.
> Graceful reload is real, but the sample is too small to prove zero drops:
> state the expected count alongside.

### In production
- **Kubernetes**: `kubectl rollout undo`, Argo Rollouts `abort`, or flipping a
  blue/green service selector: seconds, like ours. Old ReplicaSets are kept
  scaled down for exactly this reason.
- **Roll back first, then revert or roll forward.** Incident runbooks say:
  *mitigate first, diagnose later*. "Roll forward" (ship a fix) is chosen only
  when rollback is impossible (e.g. a database migration already ran).
- **Connection draining and readiness gates**: load balancers stop sending new
  requests to an instance before it is removed and let in-flight ones finish.
- **Retries need idempotency**: clients retry safe requests with backoff and
  jitter. Unsafe operations (payments) use **idempotency keys** so a retry cannot
  pay twice.
- **Time to restore** (MTTR) is one of the four DORA metrics; teams rehearse
  rollbacks in **game days**.

---

## Stretch (optional)

1. **Shadow before canary**: duplicate every request to the candidate, return
   only stable's answer, compare decisions claim by claim. It catches decision
   differences on 100% of traffic at zero user risk, at the cost of double
   compute (and side effects must be disabled).
2. **Pull requests**: protect `main` with required checks; show a PR blocked by
   the gate.
3. **Retries**: one retry in `load.py`. Retrying `/predict` is safe because
   scoring has no side effects. It becomes unsafe if the request *does*
   something: pays, writes a record twice, sends an email.
4. **A tighter judge**: how many canary requests to detect a 1.5× latency
   regression 9 times out of 10? This is a statistical power question; measure
   it by simulating with the noise distribution.

---

## Deliverables checklist (with our status)

| Deliverable | Status |
|---|---|
| `.github/workflows/ci.yml`, `gate.yaml`, `judge()`, `pyproject.toml` lint rules | ✅ |
| `first_green.png`, `red_builds.md` | ✅ |
| `noise.txt`, `canary_caught.txt`, `promoted.txt` | ✅ |
| `rollback.txt`, `revert.txt`, `load_during_release.txt` | ✅ |
| `agent_log.md` | ✅ (times/tokens not recorded) |
| `report.md` | ✅, with **two fixes suggested**: the gate-table sources (₹458.10 / 6 → ₹492 / 2, unsourced AUC CI) and the Red 4 cost (₹492 → ₹494.34) |
| `CONTRIBUTIONS.md` | ✅ (check it is signed by all members) |
| tag `lab12` | agent log says tagged and pushed |

---

## The thread through all four parts

| Part | The lesson | The industry name |
|---|---|---|
| A | CI builds the model from code + data; the gate asks whether the model is still worth it | CI/CD, reproducible builds, model validation, immutable artefacts |
| B | each stage proven by a regression that stops exactly there | required checks, fast feedback, mutation testing |
| C | judge the canary against a fair baseline, with rules set from measured noise | progressive delivery, automated canary analysis |
| D | roll back in seconds, revert through CI right after; count what is dropped | MTTR, runbooks, idempotent retries |

> **A pipeline earns trust by failing, a canary by being judged against the
> right thing, and a rollback by being timed before it is needed.**
