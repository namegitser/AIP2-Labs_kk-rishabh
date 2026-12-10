# Lab 22 Part D — should an LLM decide the claim? (Gemini 3.5 Flash-Lite, 300 claims)

Sample reproduced (seed 20261118, 300 claims, 100 rejected): model at 0.017 **₹553/claim** on the
sample (whole holdout ₹498), exactly the reference. Parser: 7 tests pass (`decide/test_parse.py`:
fence, prose, stray `}}`, "Approve", "3%", empty/garbage → review, the hybrid rule); **0 invalid
replies in 900 calls**.

| Arm | ₹/claim (95% CI) | P(< ₹500) | Automated | Recall | Bad paid |
|---|---:|---:|---:|---:|---:|
| review-all | 500 | — | 0% | 1.000 | 0/100 |
| model @0.017 | 553 (465–778) | 0.35 | 5.2% | 0.990 | 1/100 |
| LLM alone, run 1 | **5,559** (3,765–7,508) | 0.00 | 75.4% | 0.580 | 42/100 |
| LLM alone, run 2 | 4,732 (3,378–6,277) | 0.00 | 76.4% | 0.570 | 43/100 |
| LLM with the model's score (hybrid) | 4,364 (2,645–6,568) | 0.00 | 70.4% | 0.680 | 32/100 |
| **GUARDED (our veto-only rule)**, llm r1/r2 | 553 (465–778) | 0.35 | 5.2% | 0.990 | 1/100 |
| GUARDED, hybrid | 555 (467–780) | 0.35 | 4.8% | 0.990 | 1/100 |

**Consistency.** 31 of 300 decisions flip between two identical runs (**10.3%**; 9 on rejected
claims). At Aurora's volume that is about 1 claim in 10 decided differently on a different day.

**Hybrid rule (`hybrid_rule`), defended.** Veto only: approve only when the model approves
(p < 0.017) and the LLM agrees; the LLM may stop an approval, never make one. A wrong veto costs
₹500; a wrong approval costs the whole claim, and the LLM alone approved 42 of 100 bad claims.
Measured: GUARDED equals the model (₹553 vs ₹553; the LLM vetoed 1 of the model's approvals in the
hybrid arm, ₹555). It neither helped nor hurt measurably on 300 claims.

**One failure, read from the reasons.** **CLM-1021302**, ₹31,500, "observation, general weakness",
cover 0.2 months: **approved** with the reason *"…during the 30-day initial waiting period when
illnesses are not covered, so it should be rejected and the potential loss of Rs 31,500 easily
exceeds the Rs 500 review cost."* The reason argues for rejection, the decision approves. The
action space has no "reject", and the LLM read "approve" as "no assessor needed" (as the reference
found with Gemini). Also **CLM-1020998**: ₹2,10,400, documents **not** complete, approved because
"accidents are exempt from the waiting period".

**What 300 claims cannot show.** Bad claims paid on the whole holdout (100 rejected claims cannot
tell 0 bad approvals from 15), and whether a veto beats the model. Local arm and `llm2` not run.

**Verdict for Aurora's head of claims.** The model decides; an LLM may only stop approvals, and on
our sample it never changed the cost; reviewing everything (₹500) remains the safe default. An LLM
alone would cost about ten times more (₹4,700–5,600 a claim) and changes its mind on 1 claim in 10.
