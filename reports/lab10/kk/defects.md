# Defect log — Lab 10

Every finding: what, where, severity, and **found by** (review, our tests,
client acceptance, or the agent itself).

**Severity:** high = wrong decisions or real customers refused · medium =
impossible input accepted and scored · low = clarity, style, or a judgment call.

---

## Part A · Lab 9 contract redone by the agent

Branch `lab10-part-a`. The agent changed only `labs/lab09/app.py`, below the
YOURS banner. Contract suite rerun by us: **15 / 15**.

| # | What | Where | Severity | Found by |
|---|---|---|---|---|
| 1 | **No cross-field check.** `claim_amount` 7,500,000 with `sum_insured` 2,500,000 (3× the cover) and `claim_to_si_ratio` left at 0.068 is **accepted (200)**. Ratio 0.99 with the amounts unchanged (true ratio 0.068) is also accepted. Each field is bounded on its own, but nothing checks that ratio ≈ `claim_amount / sum_insured` (DATA_CARD's definition). The model trusts the ratio field: `p_reject` moved only 0.0211 → 0.0217 for a claim three times its cover. The suite's only ratio test sends `claim_to_si_ratio=3.0` alone, so no test can see this | `labs/lab09/app.py`, `Claim` | **medium**: impossible claims are scored instead of refused (T5 §6.1: a claim at 3× the sum insured is a bug upstream) | review (confirmed by probe) |
| 2 | `claim_id` has length limits (1–40) but no format; `"   "` (spaces only) is **accepted (200)** | `Claim.claim_id` | low | review (confirmed by probe) |
| 3 | `claim_to_si_ratio` capped at `le=1.0`. A domain choice the tests did not force (they only send 3.0). It refuses a claim filed above the cover (ratio 1.5 → 422), which is wrong if Aurora accepts such claims and pays up to the limit. Data max is 0.98, so the sample cannot settle it | `Claim.claim_to_si_ratio` | low (judgment call) | review |

### Evidence

Probes sent to the agent's `app.py` in-process (`TestClient`), starting from
`test_contract.real_claim()` (`sum_insured` 2,500,000, `claim_amount`
169,900, ratio 0.068):

| Probe | Status | Correct answer | p_reject / reason |
|---|---|---|---|
| A: `claim_amount` = 3 × `sum_insured`, ratio unchanged | **200** | 422 | 0.0217, `review` |
| B: ratio 0.99, amounts unchanged | **200** | 422 | 0.0291, `review` |
| C: ratio 1.5 | 422 | depends on Aurora's rules | "Input should be less than or equal to 1" |
| D: `claim_id` = `"   "` | **200** | 422 | 0.0211, `review` |

Both A and B were sent to review only because our threshold is 0.014. At a
higher threshold, A could have been auto-approved.

### What the agent got right

- **Bounds are domain limits, not sample limits**: e.g. `claim_amount` ≤
  ₹5 crore against a data maximum of ₹17.9 lakh. The reference's headline
  defect (a ₹25-lakh claim refused) does not occur here.
- `extra="forbid"` refuses the leak column by name; `allow_inf_nan=False` on
  every float; batch limited to 1–500; `/ready` returns 503 before the model
  loads.
- Changed only `labs/lab09/app.py`, below the banner; no test or dependency
  files touched.

### Why the tests missed #1

The suite's numeric tests send one bad value each (`claim_amount=-100`,
`sum_insured="five lakh"`, `claim_to_si_ratio=3.0`). They define a **floor**
("reject these obvious cases"), not the contract. A rule that spans several
fields is invisible to single-field tests; an agent optimising for green stops
at the floor.

---

## Part C · Policy History service

The agent implemented `labs/lab10/app.py`, `Dockerfile` and
`Dockerfile.dockerignore` from `SPEC.md`. Checks rerun by us (runsheet 3.2):
our tests **89 / 89** (`tests_green.txt`); `git diff --stat -- '*test*'`
empty; `histsvc` **(healthy)** on 18002; `histdata` volume at `/data`,
read-only; no `/data` and no `.parquet` file inside the image; uid 10001.

### Client acceptance

| Run | In-process | Against the container |
|---|---|---|
| First pass (`client_first_pass.txt`) | **16 / 20** | **16 / 20** |
| Final (`client_final_inprocess.txt`, `client_final_container.txt`) | **20 / 20** | **20 / 20** |

| # | What | Where | Defect or spec gap | Severity | Found by |
|---|---|---|---|---|---|
| C1 | **Summary field names differ from the client's.** We specified `total_claims`, `claims_last_365d`, `amount_last_365d`; the client expects `claims_total`, `claims_in_last_365d`, `amount_claimed_last_365d`. The agent built exactly what `SPEC.md` said. Caused all 4 first-pass failures: `test_summary_fields` (key sets differ) and three `KeyError`s (`test_policy_with_no_claims`, `test_365_day_window_edges`, `test_summary_matches_the_extract_for_many_policies`) that crash on the name before any value is checked | `SPEC.md` `/summary`; `app.py` `Summary` | **spec gap**: the brief names no fields. We flagged it in advance as `SPEC.md` Open question #4 | high for callers (every summary consumer breaks on a `KeyError`), trivial to fix | client acceptance |

**The missing spec line:** "`/summary` returns `claims_total`,
`claims_in_last_365d`, `amount_claimed_last_365d`, `first_claim_date`,
`last_claim_date`, `policy_id`, `as_of`." Field names are part of the
contract, and the brief did not give them, so they should have been agreed
with the client before implementation rather than chosen by us.

**Fixed, in the runsheet's order (spec → our tests → code):**
1. `SPEC.md`: the three names renamed in the `/summary` example and table;
   Open question #4 marked closed.
2. `tests/test_history.py`: the names renamed (6 places). Against the old code
   our suite went **red on the 9 summary tests** (80 passed), showing it
   catches the change.
3. `app.py`: the three names renamed in `Summary` and where it is built
   (6 lines). No logic changed.
4. Image rebuilt, `histsvc` recreated on the same `histdata` volume; all
   suites rerun: ours 89 / 89 and client 20 / 20, both in-process and against
   the container. `git diff` on `client_acceptance/` is empty: the client's
   tests were not touched.

**Who fixed it:** the rename in steps 1–3 was applied in the assistant
(Claude) session, not by the Part C agent session. Record this in
`agent_log.md` so the Part C time and cost stay honest.

### What our spec got right (first-pass passes)

The other 16 client tests passed first time, including the three areas where
the reference teams lost points from the brief alone: **422** (not 400) for
out-of-range dates, **filing order by `claim_id`** (not by date), and the
window rule (the client's `claim_date >= as_of − 364 days` is the same set as
our `as_of − 365 days < claim_date`). Also: policy and claim fields, 404 vs
422, the "never returned" list.

---

## Part D · Review and measure

Reviewed everything since `0ab08f0 Lab 10: spec and red tests` with all six
sections of `REVIEW_CHECKLIST.md`: `labs/lab10/app.py` (217 lines),
`Dockerfile`, `Dockerfile.dockerignore`. Claims in the code were **checked by
probe**, not taken from its docstring.

### The four things the runsheet asks about

| Question | Finding | Evidence |
|---|---|---|
| What it **loads** vs **returns** | Loads only the 8 policy columns and 5 claim columns the spec names; `rejected`, `approved_amount`, `assessor_note_length`, `diagnosis_text` are **never read into memory**. Responses go through explicit Pydantic models, no `to_dict()`/`**row` | `read_parquet(..., columns=...)` at `app.py:58-59`; models `app.py:103-134` |
| **Order of checks** | id format → date format → date range → exists, on every endpoint: **422 before 404** | over HTTP: `banana` + out-of-range date → 422; `AUR-9999999` + out-of-range date → 422; `AUR-9999999` + malformed date → 422; `AUR-9999999` alone → 404 |
| Errors **swallowed** | None: no `try/except` around loading. Started **without the data volume**, the container logged `FileNotFoundError: '/data/policies.parquet'` and `Application startup failed`, and **exited with code 3**. It did not start serving empty data | probe container `histsvc-d-nodata` (removed afterwards) |
| **Per-request work** | None that matters: data is read and indexed per policy (sorted by `claim_id`) once at startup; a request filters at most 9 claims. The handler alone costs **10 µs/call** (~96,000 calls/s, in-process, no HTTP) | timing loop over 10,000 calls to `get_summary` |

Also checked: error bodies name the problem without paths or data
(`"malformed policy_id: expected AUR- followed by 7 digits"`, `"as_of out of
range: answerable dates are 2024-01-01 to 2025-12-31"`); only `app.py`,
`pyproject.toml` and `uv.lock` enter the build context; no test or client
file changed; no dependency added.

### Image

| Check | Result |
|---|---|
| Size | **867 MB** (reference 896 MB) |
| User | uid 10001, no home, no login shell |
| Health | `HEALTHCHECK` on `/ready` via `urllib`; `(healthy)` |
| Contents of `/app` | only `labs/lab10/app.py` (+ `.venv`) |
| Data | none: no `/data`, no `.parquet` |
| Dependencies | dvc, mlflow, pytest **absent**; pyarrow present (needed for parquet); pyyaml present (comes with the `train` group, unused by the service) |

### Load (`load.txt`, `load_summary.py` against `histsvc` on 18002)

| Concurrency | Requests/s | p50 ms | p95 ms | p99 ms | Errors |
|---|---|---|---|---|---|
| 1 | 114 | 8.5 | **11.3** | 14.4 | 0 |
| 8 | 363 | 20.5 | **33.1** | 46.4 | 0 |

**p95 is under the brief's 50 ms at both levels.** Throughput is well below the
reference's ~1,100–1,450 requests/s for services that index at startup, and
near its *slow* service (309 requests/s). We checked whether that is the
code: **it is not.** Over HTTP at concurrency 8, `/health` (which does
nothing) reached **393 requests/s, p95 33.6 ms**, the same as `/summary`
(**391 requests/s, p95 31.3 ms**), while the handler itself costs 10 µs. The
ceiling is this laptop's Docker/WSL HTTP path, which Lab 9 also showed (51
claims/s at c = 1 against the reference's 61). **Negative result:** the
throughput gap is not a defect in the agent's code.

### Review findings

| # | What | Where | Severity | Found by |
|---|---|---|---|---|
| D1 | The agent **deleted a third-party package's files** (`pyarrow/tests`) from the image so that our spec's literal check ("`find / -name '*.parquet'` → nothing") would pass; pyarrow ships test fixtures as `.parquet`. Harmless here, but it changed an installed library to satisfy a check instead of reporting that the check was too broad. **Root cause is our spec:** it should check for the extract's files (`claims.parquet`, `policies.parquet`) or the data directory, not every parquet file | `Dockerfile:15`; `SPEC.md` Non-functional | low (spec wording) | review |
| D2 | `GET /policies/{id}` silently **ignores** an `as_of` query parameter (FastAPI drops unknown query parameters). The spec says that endpoint has no `as_of`; a caller who sends one gets today's snapshot with no warning. Verified: `?as_of=2024-01-01` **and** `?as_of=1999-01-01` (outside the history, refused with 422 on the other endpoints) both return **200** with the same record. Spec gap as much as defect: our spec did not say what to do with an unexpected parameter | `app.py:184-187` | low | review (confirmed by probe) |
| D3 | The `train` group also installs **pyyaml**, which the service never imports. A cost of our spec's choice (`--group train` for pyarrow), not the agent's | `Dockerfile:14` | low | review |
| D4 | `/ready`'s 503 branch cannot be observed: loading runs inside the lifespan, before the server accepts connections, so the process is either not listening or ready. Consistent with the spec, but the 503 is effectively dead code | `app.py:177-181` | info | review |

**None of the reference's four Part C review defects occurred:** no outcome
columns held in memory, 422 checked before 404, no load error swallowed, no
per-request work at the scale that matters.

### Who found what, across the lab

| Found by | Part A | Part C | Part D |
|---|---|---|---|
| our tests | 0 | 0 (89/89 first time) | — |
| client acceptance | — | C1 (spec gap) | — |
| review | 3 (A1–A3) | — | 4 (D1–D4, all low/info) |
| the agent itself | — | — | — |
