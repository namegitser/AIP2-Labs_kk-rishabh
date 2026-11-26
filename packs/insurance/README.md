# Insurance pack — Aurora claims assistant

Aurora's health-insurance policy wording (Module 1's corpus, 30 documents, one
of them ARCHIVED) and 300 open claims from the latest month, each already scored
by the course's reference claims-triage model: Lab 11's retrained model (bundle
`201ae08c`, threshold 0.017), the same kind of model you built in Labs 8–13.
After Lab 13, Aurora reviews every claim and uses the score only to order the
queue, which is why `refer_claim` changes nothing without a person's approval.

All data is synthetic. Load the tools with `from packs.insurance import tools`.

## Tools

| Tool | What it does |
|---|---|
| `search_policy(query, k)` | BM25 over policy sections |
| `get_policy_document(doc)` | one whole document |
| `get_claim(claim_id)` | an open claim and its policy |
| `score_claim(claim_id)` | the model's p_reject and decision (review / auto_approve) |
| **`refer_claim(claim_id, reason)`** | ACTION: refer to a human assessor |

The **bold** tool is the pack's action: it changes the world (here, a line in
the action ledger, `packs/common/ledger.py`). Every other tool only reads.

## Rules the tasks hold you to

- Quote only current documents; `claims-timelines-2024-ARCHIVED` is for reference.
- Refer a claim only when the model says `review` (or the task gives another reason).
- Arithmetic on policy limits (room rent, co-payment, waiting periods) is multi-hop:
  the claim gives plan and sum insured, the policy wording gives the rule.

## Tasks

`tasks_dev.jsonl`: ten tasks with their checks, for building and debugging.
`tasks_blind.jsonl`: eight tasks without checks; your instructor grades those.
`packs/common/grade.py` explains every check type. A run succeeds only if every
check passes, including checks that an action did, or did not, happen.
