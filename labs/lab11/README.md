# Lab 11 — The Skew
**3 hours · Teams of three · Prepared by T5 §4 and T6 · Coding agents allowed**

> **Read [`OVERVIEW.md`](OVERVIEW.md) first.** Keep [`CONCEPTS.md`](CONCEPTS.md)
> and [`CODE_GUIDE.md`](CODE_GUIDE.md) open, and follow
> [`RUNSHEET.md`](RUNSHEET.md) in the room. This file is the brief.

---

## The problem

From next month Aurora's claims system stops sending `claims_in_last_90d` with
each claim. It sends `policy_id` and `claim_date`, and the triage service has
to work the number out itself, from the claims already on the policy.

The model was trained on a column of the same name, produced by the nightly
warehouse job in `batch_job.sql`.

**Find out whether the two are the same thing. Measure what any difference
costs. Make training and serving use one definition, retrain, and restate the
business case honestly. Then make sure nobody can reintroduce the difference
without a test going red.**

---

## Targets

The last column is the reference solution, measured in the course container
on the reference Lab 8 model (threshold 0.018).

| What | Target | Reference |
|---|---|---|
| The definition | one sentence a claims manager can check, and code that does exactly that | "other claims on the policy, filed before this one, dated within the 90 days up to and including its date" |
| Batch vs online | disagreement measured; the cause explained from the SQL | differ on **100%** of claims; on **22.4%** by more than the claim counting itself; mean **1.533 vs 0.266** |
| Damage, at your threshold | AUC and ₹/claim, evaluated vs served | AUC **0.9218 → 0.9025**; ₹466 → ₹482 (+₹1.1 crore/yr); 31 decisions change |
| Damage, at a second threshold | the same, at your Lab 8 F1-optimal threshold | at 0.225: reject recall **0.750 → 0.631**; ₹3,771 → **₹6,059** per claim |
| One definition | `features.py` imported by the pipeline and the service; nothing else counts claims | — |
| Retrained model | AUC and the new operating point, with its uncertainty | AUC **0.9162**; 0.017 → **₹498/claim, 6.6%** automated; beats review-everything in **59.5%** of bootstrap resamples |
| v2 contract | 18 / 18 in-process **and** against the container | 18 / 18 both |
| History not in the image | shown | mounted from a volume at `/data` |
| Guards | 4 / 4 pass, and **at least two shown failing** for the right reason | each red demo fails exactly one guard |

**Your numbers may differ** if your definition differs (for example, if you
exclude same-day claims). That is fine if you state the definition and defend
it. The *shape* of the result should not change: large disagreement, damage
that depends on the threshold, and a smaller honest business case.

---

## Timetable

| Time | Part | What you do |
|---|---|---|
| 0:00–0:10 | Setup | `git pull`, `dvc repro`, roles, agent log started |
| 0:10–0:45 | **A** | Discover: read the SQL, write the definition, compare |
| 0:45–1:10 | **B** | Damage: evaluated vs served, at two thresholds |
| 1:10–1:55 | **C** | One definition: the `features` stage, retrain, the new operating point |
| 1:55–2:45 | **D** | The v2 service and the guards |
| 2:45–3:00 | Show & tell | Three teams, drawn at random |

---

## Part A — Discover (35 min)

**A1.** Read `batch_job.sql` and the column's entry in `DATA_CARD.md`. In two
sentences: what does the batch job count, and what does the column's name
promise?

**A2.** Write your definition in words (the box in `features.py`), then
`claims_in_last_90d()`.

**A3.** `skew_report.py --compare`. Report the disagreement rates and means.
Answer the report's question: why is the online value never larger than the
batch value?

---

## Part B — The damage (25 min)

**B1.** `skew_report.py --damage` at your cost-optimal threshold. Report
evaluated vs served: AUC, automation, bad claims paid, ₹/claim, and the annual
difference.

**B2.** The same at your Lab 8 F1-optimal threshold. Report the same row.

**B3.** Explain, in three sentences, why the damage is so different at the two
thresholds.

---

## Part C — One definition (45 min)

**C1.** Add a `features` stage to `dvc.yaml` that runs `build_features.py`,
point `labs/lab08/params.yaml`'s `data.path` at its output, and make `train`
depend on it. `dvc repro`: `features → train → operating_point → bundle`.

**C2.** Report the retrained model's AUC and its new operating-point table.

**C3.** `python labs/lab11/bootstrap.py`: the new cost-optimal ₹/claim with a
95% interval. Does the model still beat reviewing everything?

**C4.** Restate the Lab 8 business case in two sentences, honestly.

---

## Part D — The v2 service and the guards (50 min)

**D1.** `labs/lab11/app.py`: the v2 contract, and the feature computed with
`features.py` (CODE_GUIDE §5). `test_contract_v2.py`: 18 / 18 in-process.

**D2.** The image: `labs/lab11/Dockerfile`, with the history supplied at run
time on a volume. If it crashes at start, read the logs and fix the cause. If
it does not (because Lab 10 already moved `pyarrow`), say why it *would* have
crashed before Lab 10, and why the in-process tests could not have caught it.

**D3.** `test_contract_v2.py` against the container: 18 / 18.

**D4.** The four guards in `test_no_skew.py`: 4 / 4.

**D5.** Break it twice, on purpose: point training back at the batch column,
and make the window centred. Show which guard catches each. Put everything
back.

---

## Deliverables

Committed and tagged **`lab11`**:

1. **Code:** `labs/lab11/features.py`, `app.py`, `test_no_skew.py`,
   `Dockerfile`, `Dockerfile.dockerignore`; `dvc.yaml` with the `features`
   stage and its `dvc.lock`; `labs/lab08/params.yaml`; `pyproject.toml` and
   `uv.lock` if you changed them
2. **Evidence** in `reports/lab11/`: `compare.txt`, `damage_cost_opt.txt`,
   `damage_second_threshold.txt`, `operating_point_v2.txt`, `bootstrap.txt`,
   `contract_v2_inprocess.txt`, `contract_v2_container.txt`, `guards.txt`,
   `red_demos.txt`, `agent_log.md`
3. **`reports/lab11/report.md`**, at most three pages:
   - the SQL line, your definition, and what each word of it rules out
   - the damage table at two thresholds, and why they differ
   - the retrained operating point with its uncertainty, and the restated business case
   - why a container can crash while its in-process tests pass
   - the four guards and the two red demos
   - one surprise, one negative result
4. **`reports/lab11/CONTRIBUTIONS.md`**, signed by all three

---

## Rubric (4% of the course)

| Criterion | Weight | Full marks means |
|---|---|---|
| Discovery | 20% | The cause located in the SQL; a precise definition in words; the compare numbers |
| Damage | 25% | Evaluated vs served at two thresholds, in AUC and rupees; the difference explained |
| One definition | 20% | One module used by pipeline and service; retrained; new operating point with uncertainty; an honest restated business case |
| Guards | 25% | Four tests passing, and at least two shown failing for the reason they exist; contract v2 in both modes; history not in the image |
| Honesty and the agent log | 10% | Every claim has a number; agent-written code identified and defended |

**No number, no claim. Fabricated numbers score zero. Honest negative results
score full marks**, and this lab contains at least one.

---

## Stretch

1. **Performance regression.** Your serving dependencies changed in D2. Run
   `labs/lab11/load.py` against the v2 image and against your Lab 9 image,
   **back to back in one sitting**. Did anything get slower? Find out why before
   you fix it. (The reference found two separate causes, and measured each.)
2. **A second history feature.** Add `claims_in_last_365d` through the same one
   definition, retrain, and show the guards still hold.
3. **Point-in-time audit.** Every other feature in `params.yaml`: could any of
   them also be computed differently at serving time? Pick the most suspicious
   and argue it either way, with evidence.
