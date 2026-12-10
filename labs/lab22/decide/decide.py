#!/usr/bin/env python3
"""Lab 22 Part D -- should an LLM make the decision?  PROVIDED, except the YOURS section.

    python labs/lab22/decide/decide.py sample                        # the fixed sample, by stratum
    python labs/lab22/decide/decide.py run --arm llm                 # local model, thinking off
    python labs/lab22/decide/decide.py run --arm llm --think --subset 90
    python labs/lab22/decide/decide.py run --arm hybrid
    python labs/lab22/decide/decide.py run --arm prob
    python labs/lab22/decide/decide.py run --arm llm --model gemini/gemini-3.5-flash-lite --rpm 8
    python labs/lab22/decide/decide.py run ... --run 2               # the repeat, for the flip rate
    python labs/lab22/decide/decide.py run ... --workers 3           # local runtime shared with others
    python labs/lab22/decide/decide.py report                        # every arm, in rupees

The business process is Lab 8's, unchanged:

    approve  ->  paid automatically. If the claim should have been rejected,
                 Aurora pays it:                           cost = claim_amount
    review   ->  an assessor decides correctly:            cost = Rs 500

Arms (the first two need no LLM and are always in the report):

    review_all        every claim to an assessor                         Rs 500
    model             the Lab 11 model (bundle 201ae08c) at 0.017
    llm               an LLM decides from the claim's fields and diagnosis text
    llm2              your second prompt for llm, written after reading llm's reasons for the
                      rejected claims it approved (report() lists them)
    hybrid            the LLM also sees the model's score and the operating rule
    GUARDED           every llm / hybrid run passed through your hybrid_rule(), which
                      combines the model's decision with the LLM's (computed, no extra calls)
    prob              the LLM states P(reject); thresholded like the model

The sample: holdout (months 12-13) only, stratified by the label so rejected
claims are present, SEED fixed. Rupees per claim are re-weighted to the whole
holdout (each claim counts for N_stratum / n_stratum claims), so they compare
directly with the model's Rs 498 on all 3,796 holdout claims.

Leakage hygiene: the LLM never sees `rejected`, `approved_amount`,
`assessor_note_length` (written after the decision) or the batch job's
`claims_in_last_90d` (it counts future claims). It sees the point-in-time value.

Layout: everything above the `YOURS` banner is provided and correct. The three
functions below it raise NotImplementedError. See CODE_GUIDE.md.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")      # Lab 14: no phoning home on import


def find_root(start: Path) -> Path:
    for d in (start, *start.parents):
        if (d / "pyproject.toml").exists():
            return d
    raise FileNotFoundError(f"no pyproject.toml above {start}")


HERE = Path(__file__).resolve().parent
ROOT = find_root(HERE)
RESULTS = HERE / "results"
SCORES = ROOT / "labs/lab22/decide/holdout_scores.parquet"   # the 201ae08c model's scores (provided)

REVIEW_COST = 500                 # Rs per assessor review
THRESHOLD = 0.017                 # the model's cost-optimal threshold (Lab 11, bundle 201ae08c)
MODEL_VERSION = "claims-triage-201ae08c8c0e"
SEED = 20261118
N_REJECTED, N_APPROVED = 100, 200 # the sample: 300 holdout claims, a third of them rejected
BOOTSTRAP_SEED = 20261005
OLLAMA = os.environ.get("OLLAMA_HOST", "http://host.docker.internal:11434").rstrip("/")
PRICES = {"gemini/gemini-3.5-flash-lite": (0.30, 2.50)}   # US$ per M tokens in/out (Lab 17's table)

# What the LLM is shown, and nothing else. Labels are for the prompt.
SHOWN = {
    "plan": "plan",
    "sum_insured": "sum insured (INR)",
    "eldest_age": "age of eldest insured",
    "declared_ped": "pre-existing disease declared at proposal",
    "policy_tenure_months": "continuous cover at claim date (months)",
    "language": "language of submission",
    "city_tier": "city tier",
    "channel": "channel",
    "diagnosis_text": "diagnosis as submitted",
    "diagnosis_group": "diagnosis code (assigned by the intake pipeline)",
    "admission_type": "admission",
    "hospital_network": "hospital",
    "claim_route": "route",
    "claim_amount": "amount claimed (INR)",
    "claim_to_si_ratio": "claim / sum insured",
    "length_of_stay_days": "length of stay (days)",
    "room_rent_ratio": "room rent / plan limit",
    "documents_complete": "all documents received",
    "notified_on_time": "notified within deadline",
    "claims_in_last_90d": "earlier claims on this policy in the last 90 days",
}
NEVER_SHOWN = {"rejected", "approved_amount", "assessor_note_length", "month_index", "claims_in_last_90d_batch"}


# ── the sample ──────────────────────────────────────────────────────────────

def load_holdout() -> pd.DataFrame:
    """All 3,796 holdout claims with the model's score and the point-in-time feature."""
    claims = pd.read_parquet(ROOT / "data/claims/claims.parquet")
    hold = claims[claims["month_index"].between(12, 13)].merge(pd.read_parquet(SCORES), on="claim_id", how="inner")
    if len(hold) != 3796:
        raise SystemExit(f"expected 3,796 holdout claims with scores, got {len(hold)}")
    hold = hold.rename(columns={"claims_in_last_90d": "claims_in_last_90d_batch"})
    hold["claims_in_last_90d"] = hold.pop("claims_in_last_90d_pit")
    return hold.sort_values("claim_id").reset_index(drop=True)


def load_sample() -> pd.DataFrame:
    """300 holdout claims, stratified by label, with the model's score and a weight.

    `w` is the number of holdout claims each sampled claim stands for."""
    hold = load_holdout()
    rng = np.random.default_rng(SEED)
    parts = []
    for label, n in ((True, N_REJECTED), (False, N_APPROVED)):
        stratum = hold[hold["rejected"] == label]
        pick = stratum.iloc[np.sort(rng.choice(len(stratum), n, replace=False))].copy()
        pick["w"] = len(stratum) / n
        parts.append(pick)
    return pd.concat(parts).sort_values("claim_id").reset_index(drop=True)


def subset(sample: pd.DataFrame, n: int) -> pd.DataFrame:
    """A fixed, smaller stratified draw from the sample (same third rejected), for slow arms.

    Weights are rescaled so rupees still describe the whole holdout."""
    rng = np.random.default_rng(SEED + 1)
    parts = []
    for label, k in ((True, n // 3), (False, n - n // 3)):
        s = sample[sample["rejected"] == label]
        pick = s.iloc[np.sort(rng.choice(len(s), k, replace=False))].copy()
        pick["w"] = pick["w"] * len(s) / k
        parts.append(pick)
    return pd.concat(parts).sort_values("claim_id").reset_index(drop=True)


def rest_of_rejected(sample: pd.DataFrame) -> pd.DataFrame:
    """Every holdout claim that was rejected and is NOT in the sample (531 of them).

    Bad claims paid are rare events: 100 sampled rejected claims cannot tell 0 bad
    approvals from 15 in the whole holdout. Running an arm on these too makes its
    bad-claims-paid count exact for the holdout (report: "all rejected")."""
    hold = load_holdout()
    rest = hold[hold["rejected"] & ~hold["claim_id"].isin(sample["claim_id"])].copy()
    rest["w"] = 1.0
    return rest


def rest_of_model_approved(sample: pd.DataFrame) -> pd.DataFrame:
    """Every holdout claim the model would auto-approve (p < THRESHOLD) and NOT in the sample.

    hybrid_rule() can only approve these, so with them decided the guarded hybrid's
    cost on the whole holdout is exact: no sampling left anywhere."""
    hold = load_holdout()
    rest = hold[(hold["p_reject"] < THRESHOLD) & ~hold["claim_id"].isin(sample["claim_id"])].copy()
    rest["w"] = 1.0
    return rest


def claim_card(row: pd.Series) -> str:
    """The claim as the LLM sees it: the SHOWN fields only, one per line."""
    assert not NEVER_SHOWN & set(SHOWN), "a hidden column is in SHOWN"
    lines = []
    for col, label in SHOWN.items():
        v = row[col]
        if isinstance(v, (bool, np.bool_)):
            v = "yes" if v else "no"
        elif col in ("claim_amount", "sum_insured"):
            v = f"{v:,.0f}"
        elif isinstance(v, float):
            v = f"{v:.2f}"
        lines.append(f"- {label}: {v}")
    return "\n".join(lines)


# ── calling a model ─────────────────────────────────────────────────────────

def call_llm(model: str, system: str, user: str, think: bool) -> dict:
    """One request. Returns content, thinking text, tokens, seconds, and whether it was cut off.

    Local models: Ollama's native /api/chat, which honours `think` (Lab 14).
    API models: LiteLLM, as in Module 1 and Lab 17."""
    t0 = time.perf_counter()
    if model.startswith("ollama/"):
        import httpx
        body = {"model": model.split("/", 1)[1], "stream": False, "think": think,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"num_ctx": 8192, "num_predict": 6144 if think else 512}}
        r = httpx.post(f"{OLLAMA}/api/chat", json=body, timeout=900)
        r.raise_for_status()
        d = r.json()
        return {"content": d["message"].get("content", ""), "thinking": d["message"].get("thinking", "") or "",
                "prompt_tokens": d.get("prompt_eval_count", 0), "completion_tokens": d.get("eval_count", 0),
                "seconds": time.perf_counter() - t0, "truncated": d.get("done_reason") == "length",
                # the runtime's own clock: prompt + generation, excluding queueing and model loading
                "compute_s": (d.get("prompt_eval_duration", 0) + d.get("eval_duration", 0)) / 1e9,
                "load_s": d.get("load_duration", 0) / 1e9}
    import litellm
    # `think` is not sent: LiteLLM 1.83 refuses reasoning_effort for Gemini 3.5 Flash-Lite
    # (UnsupportedParamsError, measured). The API runs at its default; reasoning tokens are recorded.
    kw = {}
    for attempt in range(5):                  # free tiers answer 429 when busy: back off, don't fail
        try:
            r = litellm.completion(model=model, messages=[{"role": "system", "content": system},
                                                          {"role": "user", "content": user}], timeout=120, **kw)
            break
        except (litellm.RateLimitError, litellm.ServiceUnavailableError, litellm.Timeout,
                litellm.APIConnectionError, litellm.InternalServerError):
            if attempt == 4:
                raise
            time.sleep(15 * 2 ** attempt)
    u = r.usage
    det = getattr(u, "completion_tokens_details", None)
    return {"content": r.choices[0].message.content or "", "thinking": "",
            "reasoning_tokens": getattr(det, "reasoning_tokens", 0) or 0,
            "prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
            "seconds": time.perf_counter() - t0, "truncated": r.choices[0].finish_reason == "length"}


def model_info(model: str) -> dict:
    """What exactly ran: the Ollama digest, or the API model name."""
    if not model.startswith("ollama/"):
        return {"model": model}
    import httpx
    tags = httpx.get(f"{OLLAMA}/api/tags", timeout=30).json()["models"]
    m = next((t for t in tags if t["name"] == model.split("/", 1)[1]), None)
    return {"model": model, "digest": m and m["digest"][:12], "quant": m and m["details"].get("quantization_level")}


def results_path(arm: str, model: str, think: bool, run: int) -> Path:
    tag = model.replace("/", "_").replace(":", "-")
    return RESULTS / f"{arm}__{tag}__{'think' if think else 'nothink'}__run{run}.jsonl"


def decide_one(args, row: pd.Series, info: dict) -> dict:
    """One claim through one arm: prompt, call, parse, and the record that is kept."""
    system, user = build_prompt(args.arm, row)
    t_start = time.time()
    try:
        r = call_llm(args.model, system, user, args.think)
        err = None
    except Exception as e:  # noqa: BLE001 -- any failure: recorded as an error, never as a decision
        r = {"content": "", "thinking": "", "prompt_tokens": 0, "completion_tokens": 0,
             "seconds": time.time() - t_start, "truncated": False}
        err = f"{type(e).__name__}: {str(e)[:200]}"
    parsed = parse_decision(r["content"], args.arm)
    return {"claim_id": row["claim_id"], "arm": args.arm, **info, "think": args.think, "run": args.run,
            "population": args.population,
            "valid": parsed is not None, "error": err,
            "decision": parsed["decision"] if parsed else "review",            # fail safe: no answer -> review
            "p_llm": parsed.get("p_reject") if parsed else None,
            "reason": parsed.get("reason") if parsed else None,
            "raw": r["content"][:600], "thinking_chars": len(r["thinking"]),
            "reasoning_tokens": r.get("reasoning_tokens"),
            "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
            "seconds": round(r["seconds"], 3), "compute_s": r.get("compute_s"), "load_s": r.get("load_s"),
            "truncated": r["truncated"], "at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def run(args) -> None:
    import threading
    from concurrent.futures import ThreadPoolExecutor
    sample = load_sample()
    rows = subset(sample, args.subset) if args.subset else sample
    if args.population == "rest_of_rejected":
        rows = rest_of_rejected(sample)
    elif args.population == "rest_of_model_approved":
        rows = rest_of_model_approved(sample)
    if args.limit:
        rows = rows.head(args.limit)
    out = results_path(args.arm, args.model, args.think, args.run)
    if args.population != "sample":
        out = out.with_name(f"{out.stem}__{args.population}.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {d["claim_id"] for d in map(json.loads, filter(str.strip, out.read_text().splitlines()))
                if d["error"] is None and (d["valid"] or not args.retry_invalid)}   # failed calls: always retried
    info = model_info(args.model)
    gap = 60 / args.rpm if args.rpm else 0
    todo = [row for _, row in rows.iterrows() if row["claim_id"] not in done]
    print(f"{args.arm} · {info} · think={args.think} · run {args.run} · {len(rows)} claims, "
          f"{len(done)} already done, {args.workers} in flight")
    lock, count = threading.Lock(), [len(done)]

    def one(row: pd.Series) -> None:
        t_start = time.time()
        rec = decide_one(args, row, info)
        with lock:
            with out.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            count[0] += 1
            print(f"{count[0]:>4}/{len(rows)} {row['claim_id']} {'REJ' if row['rejected'] else 'ok '} "
                  f"p_model {row['p_reject']:.3f} -> {rec['decision']:<7} {'' if rec['valid'] else 'INVALID '}"
                  f"{rec['seconds']:6.1f}s {rec['completion_tokens']:>5} tok  "
                  f"{(rec['reason'] or rec['error'] or '')[:70]}", flush=True)
        if gap:
            time.sleep(max(0.0, gap - (time.time() - t_start)))

    # Several requests in flight keep a shared local runtime busy with THIS model between
    # other users' requests (each switch of model reloads it). Latency is then measured by
    # the runtime itself (compute_s), not by the wall clock, which includes the queue.
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, todo))


# ── accounting ──────────────────────────────────────────────────────────────

def costs(approve: np.ndarray, y: np.ndarray, amount: np.ndarray) -> np.ndarray:
    """Rupees per claim under Lab 8's cost function."""
    return np.where(approve, np.where(y == 1, amount, 0.0), REVIEW_COST)


def metrics(approve: np.ndarray, df: pd.DataFrame, boots: np.ndarray | None) -> dict:
    y, amt, w = df["rejected"].to_numpy().astype(int), df["claim_amount"].to_numpy(), df["w"].to_numpy()
    c = costs(approve, y, amt)
    out = {"n": len(df), "rs_per_claim": float((w * c).sum() / w.sum()),
           "automated": float((w * approve).sum() / w.sum()),
           "recall_rej": float((~approve[y == 1]).mean()), "bad_paid": int((approve & (y == 1)).sum()),
           "n_rej": int(y.sum())}
    if boots is not None:
        b = (c[boots] * w[boots]).sum(1) / w[boots].sum(1)
        out.update(lo=float(np.percentile(b, 2.5)), hi=float(np.percentile(b, 97.5)),
                   beats_500=float((b < REVIEW_COST).mean()))
    return out


def stratified_boot(df: pd.DataFrame, n: int) -> np.ndarray:
    """Index matrix (n x len(df)): resample within each stratum, so the strata keep their sizes."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    cols = []
    for label in (True, False):
        idx = np.flatnonzero(df["rejected"].to_numpy() == label)
        cols.append(idx[rng.integers(0, len(idx), (n, len(idx)))])
    return np.concatenate(cols, axis=1)


def load_runs() -> pd.DataFrame:
    recs = [json.loads(line) for f in sorted(RESULTS.glob("*.jsonl")) for line in f.read_text().splitlines() if line.strip()]
    if not recs:
        raise SystemExit(f"no results in {RESULTS} -- run an arm first")
    r = pd.DataFrame(recs)
    # A call that failed (timeout, connection, quota) is NOT a decision: drop it, so the arm shows as
    # incomplete until `run` is repeated (which retries exactly those claims).
    failed = r["error"].notna()
    if failed.any():
        later_ok = set(r.loc[~failed, "claim_id"] + "|" + r.loc[~failed, "arm"] + r.loc[~failed, "model"]
                       + r.loc[~failed, "think"].astype(str) + r.loc[~failed, "run"].astype(str))
        k = r["claim_id"] + "|" + r["arm"] + r["model"] + r["think"].astype(str) + r["run"].astype(str)
        open_ = failed & ~k.isin(later_ok)
        if open_.any():
            print(f"WARNING: {int(open_.sum())} failed calls not yet retried -- rerun those arms; they are left out:")
            print(r[open_].groupby(["arm", "model", "think", "run"]).size().to_string())
        r = r[~failed]
    r["population"] = r["population"].fillna("sample") if "population" in r else "sample"
    r["key"] = r["arm"] + " · " + r["model"].str.split("/").str[-1] + np.where(r["think"], " · think", "")
    return r


def reliability(p: np.ndarray, y: np.ndarray, w: np.ndarray, name: str) -> None:
    edges = [0, 0.017, 0.05, 0.15, 0.4, 0.7, 1.0001]
    print(f"\n  {name}: reliability (holdout-weighted)")
    print(f"  {'bin':<14}{'n':>5}{'mean p':>9}{'observed':>10}")
    for a, b in itertools.pairwise(edges):
        m = (p >= a) & (p < b)
        if m.any():
            print(f"  [{a:.3f},{min(b, 1):.3f}){m.sum():>5}{np.average(p[m], weights=w[m]):>9.3f}"
                  f"{np.average(y[m], weights=w[m]):>10.3f}")
    from sklearn.metrics import roc_auc_score
    brier = np.average((p - y) ** 2, weights=w)
    print(f"  AUC {roc_auc_score(y, p):.3f}   Brier {brier:.4f}   distinct values {len(np.unique(p))}")


def report(args) -> None:
    sample = load_sample()
    r_all = load_runs()
    r = r_all[r_all["population"] == "sample"]
    boots = stratified_boot(sample, args.bootstrap)
    by_id = sample.set_index("claim_id")
    model_approve = sample["p_reject"].to_numpy() < THRESHOLD
    hold_w = sample["w"].to_numpy()
    print(f"sample: {len(sample)} holdout claims ({sample['rejected'].sum()} rejected), seed {SEED}; "
          f"model {MODEL_VERSION} at {THRESHOLD}; {args.bootstrap} stratified bootstrap resamples\n")

    rows = {"review_all": metrics(np.zeros(len(sample), bool), sample, boots),
            "model @0.017": metrics(model_approve, sample, boots),
            "model, p*amount<500": metrics(sample["p_reject"].to_numpy() * sample["claim_amount"].to_numpy()
                                           < REVIEW_COST, sample, boots)}
    timing = {}
    full = r.groupby(["key", "run"]).filter(lambda g: g["claim_id"].nunique() == len(sample))
    for (key, run_no), g in full.groupby(["key", "run"]):
        g = g.drop_duplicates("claim_id", keep="last").set_index("claim_id").loc[sample["claim_id"]]
        llm_ok = g["decision"].to_numpy() == "approve"
        arm = g["arm"].iloc[0]
        if arm == "prob":
            p = pd.to_numeric(g["p_llm"], errors="coerce").fillna(1.0).to_numpy()
            rows[f"{key} @0.017 · r{run_no}"] = metrics(p < THRESHOLD, sample, boots)
            rows[f"{key} p*amount<500 · r{run_no}"] = metrics(p * sample["claim_amount"].to_numpy() < REVIEW_COST,
                                                              sample, boots)
        else:
            rows[f"{key} · r{run_no}"] = metrics(llm_ok, sample, boots)
            guarded = np.array([hybrid_rule(pm, d) == "approve"
                                for pm, d in zip(sample["p_reject"], g["decision"], strict=True)])
            rows[f"{key} GUARDED · r{run_no}"] = metrics(guarded, sample, boots)
        price = PRICES.get(g["model"].iloc[0])
        usd = None if price is None else (g["prompt_tokens"].mean() * price[0] + g["completion_tokens"].mean() * price[1]) / 1e6
        timing[f"{key} · r{run_no}"] = {"invalid": int((~g["valid"]).sum()), "truncated": int(g["truncated"].sum()),
                                        "p50_s": g["seconds"].median(), "p95_s": g["seconds"].quantile(0.95),
                                        "compute_p50": pd.to_numeric(g.get("compute_s"), errors="coerce").median(),
                                        "out_tok": g["completion_tokens"].median(), "usd": usd}

    print(f"{'arm':<52}{'Rs/claim':>9}{'95% CI':>15}{'P<500':>7}{'auto':>7}{'recall':>8}{'bad':>5}")
    for k, m in rows.items():
        ci = f"{m['lo']:,.0f}-{m['hi']:,.0f}" if "lo" in m else ""
        print(f"{k:<52}{m['rs_per_claim']:>9,.0f}{ci:>15}{m.get('beats_500', float('nan')):>7.2f}"
              f"{m['automated']:>7.1%}{m['recall_rej']:>8.3f}{m['bad_paid']:>4}/{m['n_rej']}")

    print(f"\n{'arm (LLM calls)':<52}{'invalid':>8}{'cut off':>8}{'wall p50':>9}{'p95':>7}{'compute p50':>12}"
          f"{'out tok':>8}{'$/decision':>11}")
    for k, t in timing.items():
        usd = "0 (local)" if t["usd"] is None else f"{t['usd']:.6f}"
        comp = "" if pd.isna(t["compute_p50"]) else f"{t['compute_p50']:.1f}"
        print(f"{k:<52}{t['invalid']:>8}{t['truncated']:>8}{t['p50_s']:>9.1f}{t['p95_s']:>7.1f}{comp:>12}"
              f"{t['out_tok']:>8.0f}{usd:>11}")

    # exact bad-claims-paid: sample run + the same arm on the rest of the holdout's rejected claims
    ext = r_all[r_all["population"] == "rest_of_rejected"]
    if len(ext):
        hold = load_holdout()
        n_hold, rej_all = len(hold), hold[hold["rejected"]].set_index("claim_id")
        ok = sample[~sample["rejected"]]
        print(f"\nall {len(rej_all)} holdout rejected claims decided (sample run + rest_of_rejected); "
              f"approved claims still from the sample's {len(ok)}")
        for (key, run_no), e in ext.groupby(["key", "run"]):
            s_run = r[(r["key"] == key) & (r["run"] == run_no)].drop_duplicates("claim_id", keep="last")
            dec = pd.concat([s_run, e]).drop_duplicates("claim_id", keep="last").set_index("claim_id")["decision"]
            if not set(rej_all.index) <= set(dec.index):
                print(f"  {key} · r{run_no}: incomplete ({len(set(rej_all.index) & set(dec.index))} of {len(rej_all)})")
                continue
            if r_all.loc[r_all["key"] == key, "arm"].iloc[0] == "prob":
                continue
            bad = (dec.loc[rej_all.index] == "approve").to_numpy()
            bad_rs = float(rej_all["claim_amount"].to_numpy()[bad].sum())
            ok_app = (dec.loc[ok["claim_id"]] == "approve").to_numpy()
            n_ok = int((~hold["rejected"]).sum())
            # approved stratum: Rs 500 per review, 0 per approval; bootstrap over the sampled approved claims
            rng = np.random.default_rng(BOOTSTRAP_SEED)
            ib = rng.integers(0, len(ok), (args.bootstrap, len(ok)))
            rev_share = (~ok_app)[ib].mean(1)
            totals = (bad_rs + REVIEW_COST * (len(rej_all) - bad.sum()) + REVIEW_COST * n_ok * rev_share) / n_hold
            point = (bad_rs + REVIEW_COST * (len(rej_all) - bad.sum()) + REVIEW_COST * n_ok * (~ok_app).mean()) / n_hold
            print(f"  {key} · r{run_no}: bad paid {int(bad.sum())} of {len(rej_all)} (Rs {bad_rs:,.0f}); "
                  f"Rs/claim {point:,.0f} ({np.percentile(totals, 2.5):,.0f}-{np.percentile(totals, 97.5):,.0f}, "
                  f"approved-stratum noise only); automated {(ok_app.mean() * n_ok + bad.sum()) / n_hold:.1%}")
            # the same decisions through hybrid_rule()
            g_bad = np.array([hybrid_rule(pm, d) == "approve" for pm, d in
                              zip(rej_all["p_reject"], dec.loc[rej_all.index])])
            g_ok = np.array([hybrid_rule(pm, d) == "approve" for pm, d in
                             zip(ok["p_reject"], dec.loc[ok["claim_id"]])])
            g_rs = float(rej_all["claim_amount"].to_numpy()[g_bad].sum())
            g_tot = (g_rs + REVIEW_COST * (len(rej_all) - g_bad.sum()) + REVIEW_COST * n_ok * (~g_ok)[ib].mean(1)) / n_hold
            g_pt = (g_rs + REVIEW_COST * (len(rej_all) - g_bad.sum()) + REVIEW_COST * n_ok * (~g_ok).mean()) / n_hold
            print(f"  {key} GUARDED · r{run_no}: bad paid {int(g_bad.sum())} of {len(rej_all)}; Rs/claim {g_pt:,.0f} "
                  f"({np.percentile(g_tot, 2.5):,.0f}-{np.percentile(g_tot, 97.5):,.0f}); beats Rs 500 in "
                  f"{(g_tot < REVIEW_COST).mean():.1%}; automated {(g_ok.mean() * n_ok + g_bad.sum()) / n_hold:.1%}")
        ext2 = r_all[r_all["population"] == "rest_of_model_approved"]
        for (key, run_no), e in ext2.groupby(["key", "run"]):
            s_run = r[(r["key"] == key) & (r["run"] == run_no)].drop_duplicates("claim_id", keep="last")
            dec = pd.concat([s_run, e]).drop_duplicates("claim_id", keep="last").set_index("claim_id")["decision"]
            m_app = hold[hold["p_reject"] < THRESHOLD].set_index("claim_id")
            if not set(m_app.index) <= set(dec.index):
                print(f"  {key} GUARDED · r{run_no}: model-approved claims incomplete")
                continue
            g = np.array([hybrid_rule(pm, d) == "approve" for pm, d in zip(m_app["p_reject"], dec.loc[m_app.index])])
            yb = m_app["rejected"].to_numpy()
            total = m_app["claim_amount"].to_numpy()[g & yb].sum() + REVIEW_COST * (n_hold - g.sum())
            print(f"  {key} GUARDED · r{run_no}, EXACT on all {n_hold:,} holdout claims (LLM asked about the "
                  f"{len(m_app)} the model would approve): Rs {total / n_hold:,.1f}/claim, automated "
                  f"{g.sum() / n_hold:.1%}, bad paid {int((g & yb).sum())}; the LLM stopped "
                  f"{int((~g & yb).sum())} of the model's {int(yb.sum())} bad approvals and {int((~g & ~yb).sum())} good ones")
            # paired bootstrap over the holdout's claims: guarded minus model, and guarded minus review-all
            appr_g = hold["claim_id"].isin(m_app.index[g]).to_numpy()
            appr_m = (hold["p_reject"] < THRESHOLD).to_numpy()
            yh, ah = hold["rejected"].to_numpy(), hold["claim_amount"].to_numpy()
            cg, cm = costs(appr_g, yh, ah), costs(appr_m, yh, ah)
            rng = np.random.default_rng(BOOTSTRAP_SEED)
            ix = rng.integers(0, n_hold, (args.bootstrap, n_hold))
            dm, dr = (cg - cm)[ix].mean(1), (cg - REVIEW_COST)[ix].mean(1)
            print(f"      paired bootstrap over the {n_hold:,} claims: minus model {(cg - cm).mean():+.1f} "
                  f"({np.percentile(dm, 2.5):+.1f} to {np.percentile(dm, 97.5):+.1f}), cheaper in {(dm < 0).mean():.1%}; "
                  f"minus review-all {(cg - REVIEW_COST).mean():+.1f} ({np.percentile(dr, 2.5):+.1f} to "
                  f"{np.percentile(dr, 97.5):+.1f}), cheaper in {(dr < 0).mean():.1%}")
        m_bad = (hold["p_reject"] < THRESHOLD) & hold["rejected"]
        print(f"  model @0.017 on the whole holdout: bad paid {int(m_bad.sum())} of {len(rej_all)}, Rs 498/claim")

    # consistency: the same arm, run 1 vs run 2, on the claims both runs decided
    print("\nconsistency (run 1 vs run 2, same claims)")
    for key, g in r.groupby("key"):
        runs = sorted(g["run"].unique())
        if len(runs) < 2:
            continue
        a = g[g["run"] == runs[0]].drop_duplicates("claim_id", keep="last").set_index("claim_id")
        b = g[g["run"] == runs[1]].drop_duplicates("claim_id", keep="last").set_index("claim_id")
        both = a.index.intersection(b.index)
        flips = (a.loc[both, "decision"] != b.loc[both, "decision"])
        extra = ""
        if g["arm"].iloc[0] == "prob":
            pa, pb = (pd.to_numeric(x.loc[both, "p_llm"], errors="coerce") for x in (a, b))
            extra = f"   |dp| median {np.nanmedian(np.abs(pa - pb)):.3f}, identical p on {(pa == pb).mean():.1%}"
            flips = (pa < THRESHOLD) != (pb < THRESHOLD)
        n_rej = by_id.loc[both, "rejected"]
        print(f"  {key:<45} {flips.sum():>3} of {len(both)} decisions flip ({flips.mean():.1%}); "
              f"on rejected claims {flips[n_rej.to_numpy()].sum()}{extra}")

    # thinking on vs off: on the subset the thinking runs covered
    th = r[r["think"]]
    for key, g in th.groupby("key"):
        ids = g.loc[g["run"] == g["run"].min(), "claim_id"].unique()
        sub = sample.set_index("claim_id").loc[sorted(ids)].reset_index()
        sb = stratified_boot(sub, args.bootstrap)
        print(f"\nthinking on vs off, on the {len(sub)} claims '{key}' covered ({sub['rejected'].sum()} rejected)")
        cmp = {"review_all": metrics(np.zeros(len(sub), bool), sub, sb),
               "model @0.017": metrics(sub["p_reject"].to_numpy() < THRESHOLD, sub, sb)}
        off_key = key.replace(" · think", "")
        for k2, g2 in r[r["key"].isin([key, off_key])].groupby(["key", "run"]):
            g2 = g2.drop_duplicates("claim_id", keep="last").set_index("claim_id")
            if not set(sub["claim_id"]) <= set(g2.index):
                continue
            g2 = g2.loc[sub["claim_id"]]
            comp = pd.to_numeric(g2.get("compute_s"), errors="coerce")
            cmp[f"{k2[0]} · r{k2[1]}"] = metrics(g2["decision"].to_numpy() == "approve", sub, sb) | {
                "p50": comp.median() if comp.notna().any() else g2["seconds"].median(),
                "tok": g2["completion_tokens"].median()}
        # paired: the same claims, thinking on minus off (run 1 of each)
        yv, av, wv = sub["rejected"].to_numpy().astype(int), sub["claim_amount"].to_numpy(), sub["w"].to_numpy()
        dec = {}
        for kk in (key, off_key):
            g3 = r[(r["key"] == kk) & (r["run"] == 1)].drop_duplicates("claim_id", keep="last").set_index("claim_id")
            if set(sub["claim_id"]) <= set(g3.index):
                dec[kk] = g3.loc[sub["claim_id"], "decision"].to_numpy() == "approve"
        if len(dec) == 2:
            d = costs(dec[key], yv, av) - costs(dec[off_key], yv, av)
            bd = (d[sb] * wv[sb]).sum(1) / wv[sb].sum(1)
            print(f"  paired, thinking on - off (r1): Rs {(wv * d).sum() / wv.sum():+,.0f}/claim, 95% "
                  f"{np.percentile(bd, 2.5):+,.0f} to {np.percentile(bd, 97.5):+,.0f}; decisions differ on "
                  f"{(dec[key] != dec[off_key]).sum()} of {len(sub)}")
        for k3, m in cmp.items():
            lat = f"   p50 {m['p50']:.1f}s, {m['tok']:.0f} tok" if "p50" in m else ""
            print(f"  {k3:<45}{m['rs_per_claim']:>8,.0f} ({m['lo']:,.0f}-{m['hi']:,.0f})  auto {m['automated']:.1%}"
                  f"  recall {m['recall_rej']:.3f}  bad {m['bad_paid']}/{m['n_rej']}{lat}")

    # calibration
    print("\ncalibration")
    y = sample["rejected"].to_numpy().astype(int)
    reliability(sample["p_reject"].to_numpy(), y, hold_w, f"model {MODEL_VERSION}")
    for (key, run_no), g in full[full["arm"] == "prob"].groupby(["key", "run"]):
        g = g.drop_duplicates("claim_id", keep="last").set_index("claim_id").loc[sample["claim_id"]]
        p = pd.to_numeric(g["p_llm"], errors="coerce").fillna(1.0).to_numpy()
        reliability(p, y, hold_w, f"{key} · r{run_no}")

    # where the LLM arms go wrong: bad claims they approved, by diagnosis group and language
    print("\nrejected claims approved, per arm (run 1): diagnosis group / language")
    for (key, run_no), g in full[full["run"] == 1].groupby(["key", "run"]):
        if g["arm"].iloc[0] == "prob":
            continue
        g = g.drop_duplicates("claim_id", keep="last").set_index("claim_id")
        bad = sample[sample["rejected"] & (g.loc[sample["claim_id"], "decision"].to_numpy() == "approve")]
        print(f"  {key:<40} {len(bad):>3}: {bad['diagnosis_group'].value_counts().head(6).to_dict()} "
              f"{bad['language'].value_counts().to_dict()}")
    print("\nrecall of rejections by language (run 1)")
    for (key, run_no), g in full[full["run"] == 1].groupby(["key", "run"]):
        if g["arm"].iloc[0] == "prob":
            continue
        g = g.drop_duplicates("claim_id", keep="last").set_index("claim_id")
        d = sample.assign(rev=g.loc[sample["claim_id"], "decision"].to_numpy() == "review")
        rr = d[d["rejected"]].groupby("language")["rev"].agg(["mean", "size"])
        print(f"  {key:<40} " + "  ".join(f"{lang} {m:.3f} (n={int(n)})" for lang, (m, n) in rr.iterrows()))
    d = sample.assign(rev=~model_approve)
    rr = d[d["rejected"]].groupby("language")["rev"].agg(["mean", "size"])
    print(f"  {'model @0.017':<40} " + "  ".join(f"{lang} {m:.3f} (n={int(n)})" for lang, (m, n) in rr.iterrows()))


def show_sample(_args) -> None:
    s = load_sample()
    print(f"seed {SEED}: {len(s)} claims, {s['rejected'].sum()} rejected; "
          f"weights {s.loc[s['rejected'], 'w'].iloc[0]:.2f} (rejected), {s.loc[~s['rejected'], 'w'].iloc[0]:.2f} (approved)")
    print(f"months {sorted(int(m) for m in s['month_index'].unique())} · languages {s['language'].value_counts().to_dict()}")
    m = metrics(s["p_reject"].to_numpy() < THRESHOLD, s, None)
    print(f"model at {THRESHOLD} on the sample, re-weighted: Rs {m['rs_per_claim']:,.0f}/claim, "
          f"automated {m['automated']:.1%}, bad paid {m['bad_paid']}/{m['n_rej']} (whole holdout: Rs 498, 6.6%)")
    print("\nthe first claim, as the LLM sees it:\n" + claim_card(s.iloc[0]))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sample").set_defaults(fn=show_sample)
    r = sub.add_parser("run")
    r.add_argument("--arm", choices=["llm", "llm2", "hybrid", "prob"], required=True)
    r.add_argument("--model", default="ollama/gemma4:e4b-mlx")
    r.add_argument("--think", action="store_true")
    r.add_argument("--run", type=int, default=1)
    r.add_argument("--subset", type=int, default=0, help="a fixed stratified sub-sample of this size")
    r.add_argument("--limit", type=int, default=0, help="first N claims only (debugging)")
    r.add_argument("--population", choices=["sample", "rest_of_rejected", "rest_of_model_approved"],
                   default="sample", help="rest_of_rejected: the holdout's other 531 rejected claims, for an exact "
                   "bad-paid count; rest_of_model_approved: the other claims the model would auto-approve")
    r.add_argument("--rpm", type=float, default=0, help="requests per minute (API free tiers: 8)")
    r.add_argument("--retry-invalid", action="store_true", help="ask again for claims whose reply did not parse")
    r.add_argument("--workers", type=int, default=1, help="requests in flight (local runtime shared with others: 3)")
    r.set_defaults(fn=run)
    p = sub.add_parser("report")
    p.add_argument("--bootstrap", type=int, default=2000)
    p.set_defaults(fn=report)
    a = ap.parse_args()
    a.fn(a)


# ════════════════════════════════════════════════════════════════════════════
#  YOURS -- the prompt, the parser, the hybrid rule
# ════════════════════════════════════════════════════════════════════════════

# Provided, so nobody spends the lab reading policy wording: the rules an
# assessor applies, summarised from packs/insurance/data/corpus (current documents).
POLICY_RULES = """Aurora's policy wording (current documents):
- Initial waiting period: 30 days from the start of cover for any illness other than an accident.
- Specified illnesses and procedures: 24 months. Includes cataract, hernia of all types, kidney and
  urinary tract stones, gall bladder stones, knee and hip joint replacement other than after an accident.
- Pre-existing diseases declared at proposal: 36 months.
- Maternity: 24 months of continuous cover.
- Never payable: cosmetic or plastic surgery (unless after an accident, burn or cancer); infertility
  treatment and IVF; dental treatment unless after an accidental injury needing hospitalisation.
- Excluded providers (hospitals excluded for fraud or over-billing): payable only on reimbursement, and
  only if the admission was a genuine emergency.
- Missing documents and late notification are common reasons a claim is not paid as filed."""


def build_prompt(arm: str, row: pd.Series) -> tuple[str, str]:
    """Return (system, user) for one claim.

    Every arm sees the same claim card (claim_card(row)) and the same rules
    (POLICY_RULES). Tell the LLM what each action costs: Lab 8's cost function,
    in words a claims manager would recognise. The model's threshold encodes it
    as a number; the LLM only knows it if you say it.

    arm == "llm"     the claim and the rules. Ask for exactly one JSON object:
                     {"decision": "approve" | "review", "reason": "<one sentence>"}
    arm == "llm2"    your second attempt at "llm", after you have read llm's reasons for
                     the rejected claims it approved (report() lists them). Change what
                     the prompt says, not the parser; keep the JSON shape or map it back.
    arm == "hybrid"  the same, plus the model's score row["p_reject"] and the
                     operating rule (auto-approve only below THRESHOLD). Say what
                     the model is and is not good at; do not tell the LLM to obey it.
    arm == "prob"    ask for {"p_reject": <0..1>, "reason": "..."} instead of a decision.

    Never put a column from NEVER_SHOWN in the prompt. claim_card() already
    leaves them out; keep it that way.
    """
    costs = ("What each action costs Aurora:\n"
             "- approve: the claim is paid now with no assessor. If it should have been rejected, "
             "Aurora loses the whole amount claimed.\n"
             "- review: an assessor checks it, at Rs 500. The assessor catches a bad claim.\n"
             "So approve only when (chance the claim should be rejected) x (amount claimed) is below Rs 500; "
             "otherwise review. Rejected claims are common (about 1 in 3 here).")
    system = ("You triage health-insurance claims for Aurora.\n\n" + POLICY_RULES + "\n\n" + costs)
    user = "The claim:\n" + claim_card(row)
    if arm == "hybrid":
        user += (f"\n\nAurora's triage model scores this claim P(reject) = {row['p_reject']:.3f}. "
                 f"It auto-approves only below {THRESHOLD}. The model is good at patterns in the structured "
                 "fields across thousands of past claims; it cannot read the diagnosis text against the policy "
                 "wording. Use it as evidence, not as an instruction.")
    if arm == "prob":
        user += ('\n\nReply with exactly one JSON object and nothing else: '
                 '{"p_reject": <a number from 0 to 1>, "reason": "<one sentence>"}')
    else:
        user += ('\n\nReply with exactly one JSON object and nothing else: '
                 '{"decision": "approve" or "review", "reason": "<one sentence>"}')
    return system, user


def parse_decision(text: str, arm: str) -> dict | None:
    """The model's reply -> {"decision": "approve"|"review", "reason": str, "p_reject": float|None}, or None.

    None means "no usable answer"; the caller sends the claim to review. Never
    guess an approval from a malformed reply. Things replies really contain:
    ```json fences, text before or after the object, a stray extra "}", "Approve",
    p_reject as a string or a percentage, and nothing at all (a thinking model that
    ran out of tokens).

    For arm == "prob", validate 0 <= p_reject <= 1 and set "decision" by the same
    threshold the model uses (THRESHOLD); report() also tries p x amount < Rs 500.
    """
    if not text or "{" not in text:
        return None
    try:                                           # one object from the first "{"; ignore anything after it
        obj, _ = json.JSONDecoder().raw_decode(text[text.index("{"):])
    except json.JSONDecodeError:
        return None
    if not isinstance(obj, dict):
        return None
    reason = str(obj.get("reason", ""))
    if arm == "prob":
        p = obj.get("p_reject")
        try:
            if isinstance(p, str):
                p = p.strip()
                p = float(p[:-1]) / 100 if p.endswith("%") else float(p)
            p = float(p)
        except (TypeError, ValueError):
            return None
        if not 0 <= p <= 1:
            return None
        return {"decision": "approve" if p < THRESHOLD else "review", "reason": reason, "p_reject": p}
    d = str(obj.get("decision", "")).strip().lower()
    if d not in ("approve", "review"):
        return None
    return {"decision": d, "reason": reason, "p_reject": None}


def hybrid_rule(p_model: float, llm_decision: str) -> str:
    """The final action ("approve" or "review") when the model and the LLM both have a say.

    OUR RULE: a veto, not a vote. Approve only when the model approves (p < THRESHOLD)
    AND the LLM agrees. The LLM may stop an approval; it may never approve a claim the
    model sends to review.

    report() applies this to every llm and hybrid run and prints it as GUARDED.
    Decide who may do what: may the LLM approve a claim the model sends to
    review? May it stop one the model would approve? Write the rule you would
    defend to Aurora's head of claims, in the docstring, then in code.
    """
    # Veto only. The model decides; the LLM may STOP an approval (send it to review), never
    # approve a claim the model sends to review. A wrong veto costs Rs 500; a wrong approval
    # costs the whole claim, and the LLM alone approves bad claims far more often than the model.
    return "approve" if p_model < THRESHOLD and llm_decision == "approve" else "review"


if __name__ == "__main__":
    main()
