# Lab 13 — Code guide
### What is provided, what is yours

| File | Status | What it is |
|---|---|---|
| `telemetry.py` | provided → **copy to `labs/lab11/`** | OpenTelemetry setup from the environment; `PredictionLog` |
| `labs/lab11/app.py` | **yours to change** | instruments, spans, one log line per decision |
| `labs/lab11/Dockerfile` (+ ignore) | **yours to change** | `telemetry.py` in; `/predictions` writable |
| `ab.sh` | provided | two images, back to back, telemetry on |
| `observe.py` | provided | Prometheus + Jaeger + Grafana on the production network |
| `dashboard.json` | provided | 11 panels; `observe.py dashboard` reloads it |
| `replay.py` | provided | months 12–23 through the router, paced |
| `monitor.py` | provided, except **four functions** | fetch the log, join outcomes one month late, report, gate |
| `monitor_gate.yaml` | **yours** | every bound, with its source |
| `test_monitors.py` | provided: do not weaken | six properties your monitors must have |

---

## §1 · `telemetry.py`

- `setup(app)` does nothing unless an OTLP endpoint is set in the environment,
  so tests and the dev server run unchanged. In production `deploy.py` sets
  `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` (Prometheus),
  `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (Jaeger), `OTEL_SERVICE_NAME` and
  `OTEL_RESOURCE_ATTRIBUTES` (the container name, which becomes Prometheus's
  `instance` label).
- Metrics are pushed every 5 s. `/health` and `/ready` are not traced.
- `meter()` and `tracer()` return real instruments when set up and no-ops
  otherwise. Your code never has to check.
- `PredictionLog().write(rows)` appends JSON lines to
  `/predictions/<hostname>.jsonl`, one file per container, under a lock. If
  `/predictions` is missing or not writable it silently does nothing, which is
  why the Dockerfile step matters.

## §2 · `labs/lab11/app.py`: what to add

```python
import telemetry                                  # beside features
...
app = FastAPI(...)
telemetry.setup(app)
TRACER, METER = telemetry.tracer(), telemetry.meter()
DECISIONS = METER.create_counter("claims_decisions", unit="{claim}", description="...")
P_REJECT = METER.create_histogram("claims_p_reject", unit="1", description="...",
                                  explicit_bucket_boundaries_advisory=[...])   # your buckets
LOG = telemetry.PredictionLog()
```

Then in `decide()`:

- `with TRACER.start_as_current_span("features"):` around the frame-building,
  and another around `predict_proba`
- `DECISIONS.add(1, {...})` per claim, with the attributes you will **group by**
  (CONCEPTS "Cardinality"). The dashboard expects `decision`, `language`,
  `channel` and `model_version`
- `P_REJECT.record(p, {...})`. Choose buckets around your threshold (0.017):
  the defaults run 0–10,000 and would put every score in the first bucket
- `LOG.write([...])`, one dict per claim: `claim_id`, `claim_date`, **every
  feature the model saw**, including the `claims_in_last_90d` the service
  computed, plus `p_reject`, `decision`, `threshold`, `model_version`. The
  easiest way is to make `to_frame()` also return the rows it built

`monitor.py` reads the log by those names. The feature names are the ones in
your bundle's `metadata.json`.

## §3 · The Dockerfile

```dockerfile
RUN useradd --create-home --uid 10001 app \
 && mkdir /predictions && chown app /predictions      # BEFORE `USER app`
COPY labs/lab11/app.py labs/lab11/features.py labs/lab11/telemetry.py ./
```

and `!labs/lab11/telemetry.py` in `Dockerfile.dockerignore`. A new named volume
mounted on `/predictions` copies that folder's owner, so the service can write.

## §4 · `ab.sh`

`bash labs/lab13/ab.sh IMAGE_A IMAGE_B [ROUNDS]`. Each arm runs alone on port
18001, on the production network, with telemetry exported exactly as in
production. There is a 3 s warm-up, then 1 client, 8 clients and batches of 50,
10 s each, alternating arms. Compare only numbers from the same run.

## §5 · `monitor.py`

Provided:

- `fetch()`: `cat` the log out of the `aip2-prod-predictions` volume through a
  throwaway container (no host paths, so it works on every OS)
- `load()`: the log, de-duplicated by `claim_id` (keeping the last), joined with
  `month_index`, `rejected` (as `y`) and `claim_amount` from the claims data;
  the **training reference** = months 0–11 of `claims_features.parquet` with
  the training scores; a `tenure_band` column on both
- `report(pred, ref, as_of, bounds)`: runs your four functions on what was known
  at the end of month `as_of`, then compares with `monitor_gate.yaml`
- `history`: `report` for every month, and the first month each monitor fired

**Yours**, each with its test:

| Function | Returns | Test |
|---|---|---|
| `psi(reference, current)` | a float | 0 for the same data; > 0.25 for a 1-σ shift; finite with a new category |
| `calibration_slices(month)` | a DataFrame indexed `"column=value"`: `n`, `observed`, `expected`, `z`; slices of ≥ 30 | small z when honest, very negative z when over-predicting; small slices skipped |
| `business(month)` | `cost_per_claim_inr`, `automation_rate`, `bad_claims_paid`, `auc` | a four-claim example, by hand |
| `subgroups(month, labelled)` | `automation_en`, `automation_hi_en`, `automation_ratio`; `auc_gap` only if labelled | a ratio of 0.4, with no labels |

Split them across the team: they are independent, and each is 10–20 lines.

## §6 · `monitor_gate.yaml`

Five numbers: `psi_max`, `cost_3m_max_inr`, `slice_z_change_max`,
`automation_ratio_min`, `auc_gap_max`. `monitor.py` refuses to run while any is
`null`. The report prints what crossed which bound, so you can classify each alert.

> **An agent can write the four functions in minutes, and the tests will pass.**
> The hard part is the gate, the classification and the decision, and no agent
> knows your business case. Log what it wrote.
