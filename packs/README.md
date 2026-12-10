# Domain packs (Labs 16–18)

Five packs, one per domain. Your team works with one for Labs 16, 17 and 18.

| Pack | Domain | The action (needs human approval in Lab 17) |
|---|---|---|
| `insurance` | Aurora claims assistant: policy RAG + your claims model as a tool | `refer_claim` |
| `healthcare` | Clinical-trial eligibility screening | `refer_to_investigator` |
| `legal` | Contract clause extraction and risk flagging | `flag_for_counsel` |
| `finance` | Vendor payment reconciliation and KYC | `record_match` |
| `agritech` | Crop and price advisory in Hindi and English | `send_advisory` |

Each pack has `README.md`, `data/`, `tools.py` (plain typed Python functions),
`tasks_dev.jsonl` (with checks) and `tasks_blind.jsonl` (without).

`common/ledger.py` records every action a tool performs; `common/grade.py`
grades a run (final answer + actions) against a task's checks.

Everything is synthetic. Do not edit the data or `grade.py`: Lab 17's numbers
are compared across teams, and against the instructor's blind key.
