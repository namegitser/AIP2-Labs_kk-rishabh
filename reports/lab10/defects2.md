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
