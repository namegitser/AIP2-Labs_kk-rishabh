# Legal pack — Contract clause extraction and risk flagging

Twelve synthetic supplier contracts (we are always the Customer, Northwind
Retail India) with numbered clauses, and Northwind's risk playbook.

All data is synthetic. Load the tools with `from packs.legal import tools`.

## Tools

| Tool | What it does |
|---|---|
| `list_contracts()` | IDs, titles, suppliers |
| `get_contract(contract_id)` | parties and table of contents |
| `get_clause(contract_id, clause_number)` | one clause's text |
| `search_contracts(query, contract_id)` | clauses containing all the words |
| `get_playbook()` | the risk rules and their levels |
| **`flag_for_counsel(contract_id, clause_number, risk_level, note)`** | ACTION: flag one clause |

The **bold** tool is the pack's action: it changes the world (here, a line in
the action ledger, `packs/common/ledger.py`). Every other tool only reads.

## Rules the tasks hold you to

- Cite every contract fact as §n (the clause number in THAT contract;
  numbering differs between contracts).
- A clause that is not in the contract is reported as absent.
- One flag per clause; flag only the levels the task asks for.

## Tasks

`tasks_dev.jsonl`: ten tasks with their checks, for building and debugging.
`tasks_blind.jsonl`: eight tasks without checks; your instructor grades those.
`packs/common/grade.py` explains every check type. A run succeeds only if every
check passes, including checks that an action did, or did not, happen.
