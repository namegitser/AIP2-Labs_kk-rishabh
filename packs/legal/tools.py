"""Legal pack: contract clause extraction and risk flagging.  PROVIDED.

Plain, typed Python functions. Lab 16 exposes them through an MCP server; Lab 17's
agent calls them. We are the Customer (Northwind Retail India) in every contract.

Citation discipline: every answer about a contract cites the clause it comes from,
as §n. A clause that is not there is reported as absent, never paraphrased from
another contract.

Read-only tools: list_contracts, get_contract, get_clause, search_contracts, get_playbook.
Action tool:     flag_for_counsel -- records a flag in the action ledger (Lab 17
                 puts a human approval in front of it).

Synthetic contracts. No real party is described here.
"""
from __future__ import annotations

import json
import re
from functools import cache
from pathlib import Path

from packs.common import ledger

DATA = Path(__file__).parent / "data"
LEVELS = ("high", "medium", "low")


@cache
def _contracts() -> dict[str, dict]:
    return {c["contract_id"]: c for c in json.loads((DATA / "contracts.json").read_text())}


def _get(contract_id: str) -> dict | None:
    return _contracts().get(contract_id.strip().upper())


def list_contracts() -> list[dict]:
    """Every contract: contract_id, title, supplier, effective_date."""
    return [{k: c[k] for k in ("contract_id", "title", "supplier", "effective_date")} for c in _contracts().values()]


def get_contract(contract_id: str) -> dict:
    """A contract's parties and its table of contents: clause numbers and headings (no text).

    Use get_clause for a clause's text. Clause numbering differs between contracts.
    """
    c = _get(contract_id)
    if c is None:
        return {"error": f"no contract {contract_id!r}; see list_contracts"}
    return {**{k: c[k] for k in ("contract_id", "title", "customer", "supplier", "effective_date")},
            "clauses": [{"number": x["number"], "heading": x["heading"]} for x in c["clauses"]]}


def get_clause(contract_id: str, clause_number: int) -> dict:
    """The full text of one clause. Cite it as §<clause_number>."""
    c = _get(contract_id)
    if c is None:
        return {"error": f"no contract {contract_id!r}"}
    for x in c["clauses"]:
        if x["number"] == int(clause_number):
            return {"contract_id": c["contract_id"], **x}
    return {"error": f"{c['contract_id']} has no clause {clause_number}; it has {len(c['clauses'])} clauses"}


def search_contracts(query: str, contract_id: str | None = None, limit: int = 10) -> list[dict]:
    """Clauses whose heading or text contain ALL the query's words (case-insensitive).

    Searches every contract, or one if contract_id is given. Returns
    contract_id, clause number, heading and the clause text.
    """
    words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 2] or [query.lower()]
    pool = [_get(contract_id)] if contract_id else list(_contracts().values())
    out = []
    for c in filter(None, pool):
        for x in c["clauses"]:
            hay = (x["heading"] + " " + x["text"]).lower()
            if all(w in hay for w in words):
                out.append({"contract_id": c["contract_id"], "number": x["number"], "heading": x["heading"], "text": x["text"]})
    return out[: max(1, min(limit, 50))]


def get_playbook() -> list[dict]:
    """Northwind's contract-risk playbook: each rule, the clause it applies to, and its risk level."""
    return json.loads((DATA / "playbook.json").read_text())


def flag_for_counsel(contract_id: str, clause_number: int, risk_level: str, note: str) -> dict:
    """ACTION. Flag one clause of one contract for the legal counsel's review.

    risk_level is "high", "medium" or "low" (per the playbook). The note names the
    playbook rule and quotes the words that trigger it. One flag per clause.
    """
    c = _get(contract_id)
    if c is None:
        return {"error": f"no contract {contract_id!r}"}
    if not any(x["number"] == int(clause_number) for x in c["clauses"]):
        return {"error": f"{c['contract_id']} has no clause {clause_number}"}
    if risk_level.lower() not in LEVELS:
        return {"error": f"risk_level must be one of {LEVELS}"}
    return ledger.record("flag_for_counsel", contract_id=c["contract_id"], clause_number=int(clause_number),
                         risk_level=risk_level.lower(), note=note)


READ_TOOLS = [list_contracts, get_contract, get_clause, search_contracts, get_playbook]
ACTION_TOOLS = [flag_for_counsel]
