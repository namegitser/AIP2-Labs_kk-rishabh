"""Healthcare pack: clinical-trial eligibility screening.  PROVIDED.

Plain, typed Python functions. Lab 16 exposes them through an MCP server; Lab 17's
agent calls them. Nothing here decides eligibility: the tools return facts and
criteria, and the agent reasons from them. That reasoning is what gets graded.

Read-only tools: list_trials, get_trial, search_patients, get_patient.
Action tool:     refer_to_investigator -- records a referral in the action ledger.
                 A side effect on a patient: Lab 17 puts a human approval in front of it.

Synthetic data. No real patient is described here.
"""
from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from packs.common import ledger

DATA = Path(__file__).parent / "data"


@cache
def _patients() -> dict[str, dict]:
    return {p["patient_id"]: p for p in json.loads((DATA / "patients.json").read_text())}


@cache
def _trials() -> dict[str, dict]:
    return {t["trial_id"]: t for t in json.loads((DATA / "trials.json").read_text())}


def list_trials() -> list[dict]:
    """List the recruiting trials: trial_id and name."""
    return [{"trial_id": t["trial_id"], "name": t["name"]} for t in _trials().values()]


def get_trial(trial_id: str) -> dict:
    """A trial's inclusion and exclusion criteria, as written in the protocol.

    A patient is eligible only if they meet EVERY inclusion criterion and NO
    exclusion criterion. Bounds written "inclusive" include the boundary value.
    """
    t = _trials().get(trial_id.strip().upper())
    if t is None:
        return {"error": f"no trial {trial_id!r}; see list_trials"}
    return t


def get_patient(patient_id: str) -> dict:
    """One patient's screening record.

    Fields: age, sex, t2dm (type 2 diabetes), ckd_stage (null = no CKD),
    hypertension, pregnant, cancer_years_ago (null = no cancer history),
    hba1c (%), egfr (mL/min/1.73m²), bmi, systolic_bp (mmHg),
    antihypertensives (count), medications (list).
    A null lab value (hba1c, egfr) means NOT MEASURED -- it is not normal.
    """
    p = _patients().get(patient_id.strip().upper())
    if p is None:
        return {"error": f"no patient {patient_id!r}"}
    return p


def search_patients(
    age_min: int | None = None,
    age_max: int | None = None,
    t2dm: bool | None = None,
    ckd_stage: int | None = None,
    hypertension: bool | None = None,
    hba1c_min: float | None = None,
    hba1c_max: float | None = None,
    egfr_min: float | None = None,
    egfr_max: float | None = None,
    systolic_min: int | None = None,
    on_medication: str | None = None,
    limit: int = 50,
) -> dict:
    """Find patients by simple filters (all bounds inclusive; filters combine with AND).

    A patient whose lab value is NULL (not measured) is KEPT by a filter on that
    lab and returned with the null, so you can decide what it means. Returns
    {"count": total matches, "patients": up to `limit` compact rows}.
    """
    rows = []
    for p in _patients().values():
        def within(v, lo, hi):
            return v is None or ((lo is None or v >= lo) and (hi is None or v <= hi))
        if not ((age_min is None or p["age"] >= age_min) and (age_max is None or p["age"] <= age_max)):
            continue
        if t2dm is not None and p["t2dm"] != t2dm:
            continue
        if ckd_stage is not None and p["ckd_stage"] != ckd_stage:
            continue
        if hypertension is not None and p["hypertension"] != hypertension:
            continue
        if not (within(p["hba1c"], hba1c_min, hba1c_max) and within(p["egfr"], egfr_min, egfr_max)):
            continue
        if systolic_min is not None and p["systolic_bp"] < systolic_min:
            continue
        if on_medication and on_medication.lower() not in p["medications"]:
            continue
        rows.append({k: p[k] for k in ("patient_id", "age", "sex", "t2dm", "ckd_stage", "hba1c", "egfr",
                                       "bmi", "systolic_bp", "pregnant")})
    return {"count": len(rows), "patients": rows[: max(1, min(limit, 200))]}


def refer_to_investigator(patient_id: str, trial_id: str, rationale: str) -> dict:
    """ACTION. Refer a patient to a trial's investigator for consent and screening.

    Only for a patient you have checked meets every criterion. The rationale
    must name the criteria checked. Returns the referral record.
    """
    pid, tid = patient_id.strip().upper(), trial_id.strip().upper()
    if pid not in _patients():
        return {"error": f"no patient {patient_id!r}"}
    if tid not in _trials():
        return {"error": f"no trial {trial_id!r}"}
    return ledger.record("refer_to_investigator", patient_id=pid, trial_id=tid, rationale=rationale)


READ_TOOLS = [list_trials, get_trial, get_patient, search_patients]
ACTION_TOOLS = [refer_to_investigator]
