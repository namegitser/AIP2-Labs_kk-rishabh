# Lab 12 — Code guide
### What is provided, what is yours

| File | Status | What it is |
|---|---|---|
| `ci.template.yml` | **finish it** → `.github/workflows/ci.yml` | the pipeline: `lint` and `test` written; `reproduce`, `eval-gate`, `image`, `deploy` yours |
| `gate.yaml` | **yours** | the eval gate's bounds, each with its source |
| `canary_check.py` | provided, except **`judge()`** | sends claims through the router, splits by pool, re-scores the canary |
| `deploy.py` | provided: **read it** | production on this laptop: registry, router, release, rollback, trial |
| `gate.py` | provided | reads the pipeline's metrics, checks `gate.yaml`, exits 0 / 1 / 2 |
| `same_model.py` | provided | is the model this commit builds the one it claims? |
| `runner.sh` | provided | installs (sha256-checked), registers and runs the GitHub runner |

Everything provided runs inside the course container, finds the repo root by
searching up for `pyproject.toml`, and talks to Docker through the CLI only.
That is what lets the same code run from your terminal, from a CI job, and on
the course VM.

---

## §1 · `deploy.py`: read `cmd_release()` before you write `judge()`

```
up        network aip2-prod; volumes; registry (:18050); router (nginx, :18080)
history   copy artifacts/features/history.parquet into the history volume (docker cp)
release   pull IMAGE → start it → healthy? → first release? route 100%, done
          otherwise: start a BASELINE (the stable image, fresh) → route
          10% canary / 10% baseline / 80% stable → canary_check.py → exit 0?
          yes: route 100% to the new one, STOP (not remove) the old one
          no:  route 100% back to stable, remove canary and baseline, exit 1
rollback  canary running? drop it. Otherwise swap to the stopped previous version
trial     like a release, but measure only: nothing is promoted
status    stable / canary / previous, and the last six events
down      remove every aip2-prod container, volume and network
```

Things worth noticing in the code:

- **State lives in a volume on the router** (`/state/deploy.json`), not in your
  checkout. A CI job and your terminal see the same truth.
- **`route()` writes the nginx config, runs `nginx -t`, then reloads.** A broken
  config is refused before it can take the router down.
- **`wait_healthy()` reads Docker's HEALTHCHECK status**, the probe your Lab 9
  Dockerfile defined, and gives up after 60 s with the container's last logs.
  Every wait has a deadline.
- **`X-Pool`** on every response names the pool that answered. That header is
  what lets `canary_check.py` split the traffic.
- **Lab 13 is wired in already**: every container gets a predictions volume and
  telemetry endpoints. An image that uses neither ignores both.

## §2 · `gate.py`

`measured()` flattens `metrics.json` and `operating_point.json` into one
dictionary: `holdout_auc`, `holdout_reject_rate`, `n_iter`, `threshold`,
`cost_per_claim_inr`, `automation_rate`, `bad_claims_paid`,
`review_everything_inr`, `saving_vs_review_everything_inr`. `gate.yaml` names
any of them with `min`, `max` or both. A name the pipeline does not produce is
an error, not a skip, and an empty gate refuses to run (exit 2).

## §3 · `same_model.py`

After `dvc repro`: compares the fresh `prediction_fingerprint` with the one in
`git show HEAD:artifacts/lab08/metrics.json`. It compares only the fingerprint,
because `metrics.json` also records the machine it was built on, and a teammate
on another CPU builds the same model (Lab 8 measured it). Exit 0 same, 1
different, 2 cannot compare.

## §4 · `canary_check.py`: `judge(pools, local_version)` is yours

Provided above the `YOURS` banner:

- `sample_claims(n, seed)`: `n` claims from months 12–13, a new sample each run
- `send()`: 4 concurrent clients, `POST /predict` through the router, and a
  record per request of pool, status, latency and answer
- `rescore()`: imports **your** `labs/lab11/app.py`, loads `artifacts/bundle`
  and `artifacts/features/history.parquet`, and scores the same claims in-process
- `summarise()` per pool: `n`, `errors`, `error_rate`, `p50_ms`, `p95_ms`,
  `automation_rate`, `versions`, and for the canary `n_differ` and
  `max_abs_diff` (served vs in-process)

Yours: return a list of reasons to roll back, or `[]` to promote. Decide, with a
comment giving the number from your noise run:

1. **Too little traffic.** Below what `n` can you say nothing? Fail closed.
2. **Errors.** Any at all? More than the baseline had?
3. **Latency.** Compared with **which** pool (CONCEPTS "Why the baseline"), and
   with what ratio and slack?
4. **Fidelity.** The canary must serve the version CI evaluated, and score like
   it. How exact is exact?

`--measure-only` prints the pools and skips `judge()`. `deploy.py trial` uses it.

## §5 · `runner.sh`

`install` downloads GitHub's runner v2.337.0 into `~/actions-runner` (the home
volume, so it survives `make down`) and **checks its sha256** before unpacking
it. `register` adds the label `aip2`. `run` starts listening. `remove` takes a
fresh token and deregisters. It refuses to run outside the course container.

## §6 · `ci.template.yml`

`lint` and `test` show the pattern: `runs-on: [self-hosted, aip2]`, a fresh
`actions/checkout@v7`, then commands exactly as you would type them. Each job
starts from a clean checkout on the same runner, so every job that needs the
artefacts runs `dvc pull`. The `env:` block at the top sets `IMAGE`,
`MODEL_DIR` and `HISTORY_PATH` for every job.

> **An agent can write most of this file.** It cannot know which laptop's
> store the runner sees, why the registry is not up on the first run, or that
> the canary must be compared with a baseline. Review it against this guide.
