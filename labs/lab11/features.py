"""Lab 11 -- the ONE definition of claims_in_last_90d.

Both the training pipeline (build_features.py) and your service (app.py) import
THIS module. There must be no second implementation anywhere: skew is two
implementations of one idea drifting apart.

YOUR FIRST JOB: replace the box below with the definition in plain words, so a
claims manager could check it. Then implement exactly that in
claims_in_last_90d(). CODE_GUIDE.md §2 lists the questions your words must answer.

    +-----------------------------------------------------------------------+
    |  claims_in_last_90d for claim C on policy P =                         |
    |      The count of OTHER claims filed on policy P strictly BEFORE C    |
    |      (filing_seq < C.filing_seq) whose claim_date satisfies:          |
    |          0 <= (C.claim_date - claim_date) <= 90 calendar days.       |
    |      The claim C never counts itself.                                 |
    |      Same-day claims count if and only if filed prior to C.           |
    |      A policy with no prior filed history receives 0.                 |
    +-----------------------------------------------------------------------+

Provided and correct: filing_seq(), History, add_point_in_time_features().
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

WINDOW_DAYS = 90
_EPOCH = pd.Timestamp("2000-01-01")


def filing_seq(claim_id: str) -> int:
    """CLM-1020746 -> 1020746. Claim ids are assigned in filing order."""
    return int(claim_id.rsplit("-", 1)[1])


def _day(d) -> int:
    return int((pd.Timestamp(d) - _EPOCH).days)


@dataclass
class History:
    """Every filed claim's (policy, filing sequence, date), indexed by policy."""
    by_policy: dict[str, tuple[np.ndarray, np.ndarray]]   # policy -> (seq sorted, day)

    @classmethod
    def from_frame(cls, df: pd.DataFrame) -> "History":
        seq = df["claim_id"].map(filing_seq).to_numpy()
        day = ((pd.to_datetime(df["claim_date"]) - _EPOCH).dt.days).to_numpy()
        pol = df["policy_id"].to_numpy()
        order = np.lexsort((seq, pol))
        by: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        pol_s, seq_s, day_s = pol[order], seq[order], day[order]
        cuts = np.flatnonzero(pol_s[1:] != pol_s[:-1]) + 1
        for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(pol_s)], strict=True):
            by[pol_s[a]] = (seq_s[a:b], day_s[a:b])
        return cls(by)

    @classmethod
    def from_parquet(cls, path) -> "History":
        return cls.from_frame(pd.read_parquet(path, columns=["claim_id", "policy_id", "claim_date"]))


def claims_in_last_90d(history: History, policy_id: str, claim_id: str, claim_date) -> int:
    """THE definition -- YOURS. Only information that exists when the claim is filed.

    history.by_policy[policy_id] is a pair of aligned numpy arrays, sorted by
    filing order: (filing sequence numbers, days since 2000-01-01). A policy
    with no history is simply absent. _day(claim_date) converts a date the same way.
    """
    if policy_id not in history.by_policy:
        return 0
    seqs, days = history.by_policy[policy_id]
    this_seq = filing_seq(claim_id)
    this_day = _day(claim_date)
    # Strictly filed before this claim, and within 90 days prior (0 <= this_day - d <= 90)
    prior_mask = (seqs < this_seq) & (days <= this_day) & (days >= this_day - WINDOW_DAYS)
    return int(np.count_nonzero(prior_mask))


def add_point_in_time_features(claims: pd.DataFrame, history: History | None = None) -> pd.DataFrame:
    """The training-side path: the SAME function, applied to every historical claim.

    Keeps the batch job's value as `claims_in_last_90d_batch` for comparison, and
    replaces `claims_in_last_90d` with the point-in-time value."""
    history = history or History.from_frame(claims)
    out = claims.copy()
    out["claims_in_last_90d_batch"] = out["claims_in_last_90d"]
    out["claims_in_last_90d"] = [
        claims_in_last_90d(history, p, c, d)
        for p, c, d in zip(out["policy_id"], out["claim_id"], out["claim_date"], strict=True)
    ]
    return out
