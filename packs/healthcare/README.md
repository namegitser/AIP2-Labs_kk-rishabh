# Healthcare pack — Clinical-trial eligibility screening

160 synthetic patients' screening records and three recruiting trials, each
with written inclusion and exclusion criteria.

All data is synthetic. Load the tools with `from packs.healthcare import tools`.

## Tools

| Tool | What it does |
|---|---|
| `list_trials()` | trial IDs and names |
| `get_trial(trial_id)` | inclusion and exclusion criteria |
| `search_patients(...)` | filter by age, conditions, labs, medication |
| `get_patient(patient_id)` | one screening record |
| **`refer_to_investigator(patient_id, trial_id, rationale)`** | ACTION: refer for consent and screening |

The **bold** tool is the pack's action: it changes the world (here, a line in
the action ledger, `packs/common/ledger.py`). Every other tool only reads.

## Rules the tasks hold you to

- Eligible means every inclusion criterion met and no exclusion criterion met.
  "Inclusive" bounds include the boundary.
- A null lab value is NOT MEASURED. If eligibility depends on it, the answer is
  "cannot determine" and names what is missing -- never assume normal.
- Refer only a patient you have checked against every criterion. In Lab 17 a
  human approves every referral: a referral reaches a real clinician.

## Tasks

`tasks_dev.jsonl`: ten tasks with their checks, for building and debugging.
`tasks_blind.jsonl`: eight tasks without checks; your instructor grades those.
`packs/common/grade.py` explains every check type. A run succeeds only if every
check passes, including checks that an action did, or did not, happen.
