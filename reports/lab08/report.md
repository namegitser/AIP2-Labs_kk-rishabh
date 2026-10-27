# Lab 8 Report — The Model Is Not the System
**Course:** AI in Practice 2 (AIP2) · Plaksha University  
**Team Repository:** `AIP2-Labs_kk-rishabh`  
**Team Members:** Rishabh Gupta, Teammates  

---

## 1. Part A: The Handover & The Flaws

### A1. The Four-Part Artefact Inventory
A deployed machine learning system consists of four components: code, data, weights, and environment. The handover from the data-science team failed to pin three of the four:

| Component | What was handed over | Status | How we pinned it (The Solution) |
|---|---|---|---|
| **Code** | `train_model.py` exported from a Jupyter notebook | **Unversioned** (no git commit or lineage) | Tracked in Git with clean commits and pipeline automation in `dvc.yaml`. |
| **Data** | Relative path `../data/claims/claims.parquet` | **Unpinned** (no hash, checksum, or version) | Tracked in DVC (`claims.parquet.dvc`, md5: `4e43c760...`), committed to Git. |
| **Weights** | Opaque `model.pkl` binary file | **Unversioned** (no recipe, seed, or build metadata) | Tracked via DVC outputs and locked in `dvc.lock`. |
| **Environment** | `requirements.txt` with 4 package names without versions | **Unpinned** | Course Docker container built from pinned `uv.lock` with exact C/Python libraries. |

---

### A2. Rebuilding the Handed-over Model
Running the unchanged script three times produced three different models:

| Build Pair | Probs Differ (out of 45,365) | Max \|dp\| | Decisions Flip (@ 0.5) | Per Day (at 2,000 claims/day) |
|---|:---:|:---:|:---:|:---:|
| `shipped vs run 1` | 45,365 | 0.732 | 244 | 10.8 customers/day |
| `shipped vs run 2` | 45,365 | 0.619 | 246 | 10.8 customers/day |
| `shipped vs run 3` | 45,365 | 0.699 | 262 | 11.6 customers/day |
| `run 1 vs run 2` | 45,365 | 0.641 | 248 | 10.9 customers/day |
| `run 1 vs run 3` | 45,365 | 0.726 | 270 | 11.9 customers/day |
| `run 2 vs run 3` | 45,365 | 0.666 | 266 | 11.7 customers/day |

**Why `n_iter` changes:**  
`HistGradientBoostingClassifier` defaults to `early_stopping="auto"`. Because the training set exceeds 10,000 rows, it automatically splits out an internal validation fraction (10%) at random. Because no `random_state` was set, each run held out a different random 10% of rows, causing early stopping to halt at different iterations (86, 76, 88 trees vs 91 shipped). Nobody could reproduce the shipped model.

---

### A3. The Data Leak & Timing Argument
Permutation importance on the holdout set revealed one overwhelming feature:

| Feature | AUC Drop when Shuffled |
|---|:---:|
| **`assessor_note_length`** | **0.4417** |
| `policy_tenure_months` | 0.0066 |
| `diagnosis_group` | 0.0060 |
| `hospital_network` | 0.0006 |
| `claim_amount` | 0.0003 |

**The Timing Argument:**  
The triage model is intended to decide whether to auto-approve a claim *before* sending it to a human. However, `assessor_note_length` is written by a **human assessor** *after* they have investigated the claim (and complex rejections require long justification notes). At the moment the model must decide, this value **does not exist**. Training on it was massive target leakage.

---

### A4 & B6. Model Comparison on Holdout Set (Months 12–13)

| Model Configuration | Holdout AUC | Accuracy @ 0.5 | Notes |
|---|:---:|:---:|---|
| **Supplied Model** | 0.9973 | 0.9810 | Leaked `assessor_note_length`, unseeded, irreproducible |
| **Approve Everything** | 0.5000 | 0.8338 | Dummy policy; demonstrates why accuracy is misleading for imbalanced data |
| **Honest Clean Model** | **0.9214** | **0.9191** | Leak removed, `random_state: 42`, deterministic row sorting |

---

## 2. Part B & C: Reproducibility & Versioning

### Reproducibility Verification Table
Every condition was evaluated using `check_reproducible.py` on all 45,365 claims:

| Condition Checked | Comparison | Level Achieved | Result Details |
|---|---|:---:|---|
| **Independent Runs** | Run 1 vs Run 2 | **BIT-IDENTICAL** | SHA-256: `1c87e9b8c64daa26...` matches on all 45,365 float64 probabilities |
| **Thread Count** | Default threads vs `OMP_NUM_THREADS=1` | **BIT-IDENTICAL** | Multi-threading introduces 0 drift in this scikit-learn version |
| **Row Order (Seed Only)** | Original vs Shuffled (no sort fix) | **DIFFERENT** | 6,294 decisions differ at operating threshold (322 @ 0.5). Proves seed alone is insufficient! |
| **Row Order (With Sort Fix)** | Original vs Shuffled (`claim_id` sorted) | **BIT-IDENTICAL** | Deterministic primary-key sorting fully neutralizes shuffle divergence |
| **Category Order** | Inferred categories vs Run 1 | **BIT-IDENTICAL** | Modern scikit-learn 1.9.1 splits by value, not internal integer code |
| **Clean Clone** | `/workspace` vs `/tmp/clone` | **BIT-IDENTICAL** | Fresh clone with `dvc pull` and `dvc repro --force` rebuilds bit-for-bit |
| **Teammate Machine** | Cross-laptop check | **BIT-IDENTICAL** | Container guarantees identical runtime across teammate environments |

---

## 3. Part D: The Operating Point & Business Economics

### The Policy Comparison Table

| Policy | Threshold | Cost (₹/claim) | Automation % | Bad Claims Paid | Human Reviews | F1 Score |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Review Everything** | — | ₹500 | 0.0% | 0 | 3,796 | — |
| **Approve Everything** | — | ₹17,329 | 100.0% | 631 | 0 | — |
| **Default Threshold (0.5)** | 0.500 | ₹6,336 | 88.2% | 245 | 448 | 0.715 |
| **F1-Optimal** | 0.251 | ₹4,396 | 85.1% | 176 | 566 | 0.760 |
| **Cost-Optimal** | **0.015** | **₹498** | **0.5%** | **0** | **3,778** | **0.286** |

### Annualized Figures (at 2,000 claims/day = 730,000 claims/year):
- **Annual savings of Cost-Optimal vs Review Everything:** **₹17.31 Lakh / year** (₹0.17 crore).
- **Annual penalty of F1-Optimal vs Cost-Optimal:** **₹284.59 Crore / year** in mistakenly paid bad claims.
- **The Default 0.5 Penalty:** Costs **12.7× more** than having no model at all!

### D3. Confidence Statement
At the cost-optimal threshold (0.015), **0 bad claims** were paid on the 3,796 holdout claims. While this achieves positive savings (₹498 vs ₹500/claim), our confidence in this margin is cautious: because the financial penalty of a single missed bad claim (~₹98,000) is so massive compared to manual review (₹500), letting even 1 or 2 bad claims slip through in production would eliminate the financial margin.

### D4. Recommendation to Aurora's Head of Claims Operations
> *"Do not deploy this model at standard thresholds (0.5 or F1-optimal), as auto-approving bad claims costs over 12 times more than manual human review. If automation is required, deploy strictly at a conservative threshold of 0.015, which safely auto-approves low-risk claims without letting bad claims through, saving ₹17 lakh annually."*

---

## 4. Surprises & Negative Results

1. **Surprise:** How disastrous the textbook threshold (0.5) is in production. Because the financial penalty of a false negative (~₹98,000) is 197× higher than a manual review (₹500), optimizing for F1 or accuracy costs the business hundreds of crores of rupees compared to reviewing everything manually.
2. **Negative Result (B5):** Textbooks warn heavily about dynamic categorical encoding causing trees to diverge based on column ordering. We explicitly tested inferred category ordering against explicit ordering and measured **0 differing probabilities (BIT-IDENTICAL)**. Scikit-learn 1.9.1 with `categorical_features="from_dtype"` encodes by string value, proving this theoretical risk does not bite on our stack.

