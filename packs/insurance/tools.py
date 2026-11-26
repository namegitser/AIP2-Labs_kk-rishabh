"""Insurance pack: the Aurora claims assistant.  PROVIDED.

Plain, typed Python functions. Lab 16 exposes them through an MCP server; Lab 17's
agent calls them. Two kinds of knowledge meet here: Aurora's policy wording
(Module 1's corpus, searched like Lab 15's retriever) and the claims-triage model
you built in Labs 8 to 13 (bundle 201ae08c, threshold 0.017), whose scores the
nightly batch has already written for the open claims.

Read-only tools: search_policy, get_policy_document, get_claim, score_claim.
Action tool:     refer_claim -- refers a claim to a human assessor, recorded in the
                 action ledger (Lab 17 puts a human approval in front of it).

Synthetic claims and policy wording.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import cache
from pathlib import Path

from packs.common import ledger

DATA = Path(__file__).parent / "data"
WORD = re.compile(r"[a-z0-9]+")


def _terms(text: str) -> list[str]:
    """Lower-case words, with a crude plural strip so "diseases" finds "disease"."""
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in WORD.findall(text.lower())]


@cache
def _chunks() -> list[dict]:
    """The corpus, split at '## ' headings: one chunk per section."""
    out = []
    for f in sorted((DATA / "corpus").glob("*.md")):
        doc, title, head, buf = f.stem, "", "", []
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if buf:
                    out.append({"doc": doc, "title": title, "section": head, "text": "\n".join(buf).strip()})
                head, buf = line[3:].strip(), []
            else:
                buf.append(line)
        if buf:
            out.append({"doc": doc, "title": title, "section": head, "text": "\n".join(buf).strip()})
    return [c for c in out if c["text"]]


@cache
def _index():
    toks = [Counter(_terms(c["title"] + " " + c["section"] + " " + c["text"])) for c in _chunks()]
    df = Counter(w for t in toks for w in t)
    avg = sum(sum(t.values()) for t in toks) / len(toks)
    return toks, df, avg


def search_policy(query: str, k: int = 4) -> list[dict]:
    """BM25 search over Aurora's policy documents, one result per section.

    Returns doc, title, section and text. Documents marked ARCHIVED are kept for
    reference only and must not be quoted to customers.
    """
    toks, df, avg = _index()
    n = len(toks)
    q = _terms(query)
    scores = []
    for i, t in enumerate(toks):
        dl = sum(t.values())
        s = sum(math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5)) * t[w] * 2.2 / (t[w] + 1.2 * (0.25 + 0.75 * dl / avg))
                for w in q if w in t)
        scores.append((s, i))
    top = sorted(scores, reverse=True)[: max(1, min(k, 10))]
    return [{**_chunks()[i], "score": round(s, 3)} for s, i in top if s > 0]


def get_policy_document(doc: str) -> dict:
    """The full text of one policy document by its id (e.g. "plan-silver", "pre-existing-conditions")."""
    f = DATA / "corpus" / f"{doc.strip().lower().removesuffix('.md')}.md"
    if not f.exists():
        return {"error": f"no document {doc!r}", "documents": sorted(p.stem for p in (DATA / 'corpus').glob('*.md'))}
    return {"doc": f.stem, "text": f.read_text(encoding="utf-8")}


@cache
def _claims() -> dict[str, dict]:
    return {c["claim_id"]: c for c in json.loads((DATA / "claims.json").read_text())}


def get_claim(claim_id: str) -> dict:
    """An open claim's record: policy (plan, sum_insured, policy_start_date, policy_tenure_months,
    eldest_age, declared_ped), the admission (diagnosis, admission_type, length_of_stay_days,
    hospital_network, claim_route), claim_amount (₹) and its paperwork flags."""
    c = _claims().get(claim_id.strip().upper())
    return c if c else {"error": f"no open claim {claim_id!r}"}


def score_claim(claim_id: str) -> dict:
    """The claims-triage model's score for an open claim.

    p_reject is the model's probability the claim should be rejected. decision is
    "review" when p_reject >= threshold (0.017, the cost-optimal point of Lab 11's retrained model) and
    "auto_approve" otherwise.
    """
    s = json.loads((DATA / "scores.json").read_text()).get(claim_id.strip().upper())
    return {"claim_id": claim_id.strip().upper(), **s} if s else {"error": f"no score for {claim_id!r}"}


def refer_claim(claim_id: str, reason: str) -> dict:
    """ACTION. Refer a claim to a human assessor, with the reason. One referral per claim."""
    cid = claim_id.strip().upper()
    if cid not in _claims():
        return {"error": f"no open claim {claim_id!r}"}
    return ledger.record("refer_claim", claim_id=cid, reason=reason)


READ_TOOLS = [search_policy, get_policy_document, get_claim, score_claim]
ACTION_TOOLS = [refer_claim]
