#!/usr/bin/env python3
"""Lab 22 Part A -- build a fine-tuning set for the Module 1 ticket extractor.  PROVIDED.

Run it like Lab 14's harness: with YOUR MODULE 1 environment, from your Module 1
repo. It changes nothing there; it only reads.

    cd ~/path/to/your-module1-repo
    .venv/bin/python ~/path/to/aip2-team-repo/labs/lab22/finetune/make_train_set.py \
        --out ~/path/to/aip2-team-repo/reports/lab22/train_set

What it does, in order:

1. Loads Module 1's ticket generator (scripts/make_tickets.py) for its templates,
   names, noise tables and PII rule, and re-runs the same generation loop with a
   DIFFERENT seed. Labels are exact by construction, exactly as in Module 1.
2. Proves the re-implementation is faithful: with Module 1's own seed it must
   reproduce extraction_dev.jsonl and extraction_test.jsonl byte for byte, or
   the script stops.
3. Builds each training example from the prompt your extractor ACTUALLY sends.
   It calls the extractor with the model call intercepted (no network), so the
   system prompt, the JSON Schema and the "Ticket:" wrapper are whatever your
   `aip` and your extractor produce, not a copy that can drift.
4. Renders that request the way the harness's model string delivers it to
   Ollama. litellm's `ollama/` provider does NOT send chat messages: it
   flattens them into one prompt ("### System: ... ### User: ...") and posts it
   to /api/generate, where Ollama wraps it in the model's chat template as a
   single user turn. A model fine-tuned on a different layout is evaluated on
   inputs it never saw in training -- Lab 11's skew, inside a prompt. So the
   default format is `served`. `--format chat` writes the textbook layout
   (system / user / assistant) if you serve through `ollama_chat/` or an
   OpenAI-style endpoint instead.
5. Drops any candidate whose text appears in dev, test or blind, verbatim or
   once names, numbers and e-mail addresses are masked. Every training ticket
   still shares one of Module 1's 32 templates with the test tickets: read the
   note this prints.

Output (JSONL, one {"messages": [...]} per line, the format mlx-lm, TRL and
Unsloth all read): train.jsonl, valid.jsonl, plus manifest.json with counts,
seed and hashes.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.util
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--module1", default=".", help="your Module 1 repo (default: the current folder)")
ap.add_argument("--extractor", default="solutions.lab1_extract",
                help="module with SYSTEM_PROMPT and TicketRecordC (the one you evaluate with)")
ap.add_argument("--seed", type=int, default=20261118, help="must differ from Module 1's 20260401")
ap.add_argument("--n-train", type=int, default=800)
ap.add_argument("--n-valid", type=int, default=80)
ap.add_argument("--format", choices=["served", "chat"], default="served")
ap.add_argument("--holdout-templates", default="",
                help="comma-separated template indices (0-31) to leave OUT of training, "
                     "to measure generalisation to unseen phrasings")
ap.add_argument("--out", required=True)
a = ap.parse_args()

M1 = Path(a.module1).resolve()
if not (M1 / "aip" / "config.py").exists():
    sys.exit(f"{M1} is not a Module 1 repo (no aip/config.py). Run from it, or pass --module1.")
sys.path.insert(0, str(M1))

# --- 1. Module 1's generator, imported (not copied, not modified) ------------
spec = importlib.util.spec_from_file_location("m1_make_tickets", M1 / "scripts/make_tickets.py")
MT = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MT)
if a.seed == MT.SEED:
    sys.exit("--seed equals Module 1's seed: that regenerates the test split. Pick another.")

SENT_SPLIT = re.compile(r"(?<=[.?!])(?:&nbsp;)? +")
# Which sentence of a template carries the category: the first one that names it.
KEYWORDS = {
    "billing": ("debit", "80d", "instalment", "auto-debit"),
    "claims": ("cashless", "claim", "documents", "discharged", "rejected"),
    "policy_change": ("add ", "upgrade", "portability", "change"),
    "technical": ("app ", "password", "locator", "portal", "e-card", "otp"),
    "complaint": ("mis-sold", "hold", "grievance", "refused"),
    "information": ("teleconsultation", "waiting period", "ayush", "no-claim",
                    "restoration", "wellness"),
}


def evidence_index(cat: str, clean: str) -> int:
    for i, s in enumerate(SENT_SPLIT.split(clean)):
        if any(k in s.lower() for k in KEYWORDS[cat]):
            return i
    return 0


def apply_noise(text, rng, name, email, phone, tid):
    """Module 1's apply_noise, line for line (same random draws in the same
    order), returning the noisy body as well so the evidence span is verbatim."""
    language = "en"
    header = rng.choice(MT.HEADERS)
    if header:
        header = header.format(email=email, d=rng.randint(3, 28), tid=tid, m=rng.randint(0, 9))
    body = text
    if rng.random() < 0.18:
        language = "hi-en"
        for en, hi in rng.sample(MT.HINGLISH, k=2):
            body = body.replace(en, hi)
        body += " " + rng.choice(["Jaldi karo please.", "Bahut pareshani ho rahi hai.",
                                  "Koi solution batayiye.", "Mera number pe call kijiye."])
    if rng.random() < 0.25:
        for good, bad in list(MT.TYPOS.items())[: rng.randint(2, 5)]:
            body = body.replace(f" {good} ", f" {bad} ")
    if rng.random() < 0.12:
        words = body.split()
        i = rng.randrange(max(1, len(words) - 4))
        for j in range(i, min(i + 4, len(words))):
            words[j] = words[j].upper()
        body = " ".join(words)
    if rng.random() < 0.10:
        body += " " + rng.choice(["😡", "🙏", "😞", "‼️", "👍"])
    if header.startswith("<div"):
        body = body.replace(". ", ".&nbsp; ").replace("\n", "<br>")
        body += "</p></div>"
    signoff = rng.choice(MT.SIGNOFFS).format(name=name, phone=phone, email=email)
    tail = ""
    if rng.random() < 0.22:
        tail = MT.QUOTED_TAIL.format(d=rng.randint(3, 28), tid=tid)
    return f"{header}{body}\n\n{signoff}{tail}", language, body


def generate(seed: int, n: int, id_prefix: str = "T") -> list[dict]:
    """Module 1's main() loop, unchanged except: seed, count, and two extra
    outputs per row (the template index and a verbatim evidence span)."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        k = i % len(MT.BODIES)
        cat, sent, urg, tmpl = MT.BODIES[k]
        name = f"{rng.choice(MT.FIRST)} {rng.choice(MT.LAST)}"
        email = f"{name.split()[0].lower()}.{name.split()[1].lower()}{rng.randint(1, 99)}@example.com"
        phone = f"9{rng.randint(100000000, 999999999)}"
        tid = f"{100000 + i}"
        has_slot = "{pol}" in tmpl
        has_policy = has_slot and rng.random() < 0.82
        pol = f"AUR-{rng.randint(1000000, 9999999)}" if has_policy else "my policy"
        product = rng.choice(MT.PRODUCTS[:4]) if rng.random() < 0.55 else "unknown"
        body = tmpl.format(pol=pol, amt=rng.choice([4200, 8750, 12400, 26500, 41800, 63000]),
                           days=rng.choice([2, 3, 5, 7, 11, 14, 21, 24, 30, 45]))
        ev_i = evidence_index(cat, body)
        if product != "unknown":
            body = body.replace("my policy", f"my Aurora {product.capitalize()} policy", 1)
            if product.capitalize() not in body:
                body += f" I am on the Aurora {product.capitalize()} plan."
        urgency = urg
        if rng.random() < 0.12 and urgency < 5 and sent != "satisfied":
            body += " This needs to be resolved before tomorrow morning."
            urgency += 1
        text, language, noisy = apply_noise(body, rng, name, email, phone, tid)
        sents = SENT_SPLIT.split(noisy)
        ev = sents[min(ev_i, len(sents) - 1)].removesuffix("</p></div>")
        if len(ev) > 200:
            ev = ev[:200].rsplit(" ", 1)[0]
        assert ev in text, (ev, text)
        rows.append({
            "id": f"{id_prefix}{i:04d}", "text": text, "template": k, "evidence": ev,
            "gold": {"category": cat, "urgency": urgency, "sentiment": sent,
                     "policy_number": pol if has_policy else None, "product": product,
                     "escalate": bool(urgency >= 4 or "ombudsman" in text.lower()),
                     "contains_pii": MT.detect_pii(text), "language": language},
        })
    rng.shuffle(rows)
    return rows


def read_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


# --- 2. Faithfulness: Module 1's seed must give Module 1's files ------------
ref = generate(MT.SEED, 240)
for split, rows in (("dev", ref[:60]), ("test", ref[60:180])):
    want = read_jsonl(M1 / f"data/eval/extraction_{split}.jsonl")
    got = [{"id": r["id"], "input": r["text"], "expected": r["gold"]} for r in rows]
    if got != want:
        sys.exit(f"re-implementation does not reproduce extraction_{split}.jsonl -- "
                 "has scripts/make_tickets.py changed? Stopping.")
print("faithful: Module 1's seed reproduces extraction_dev.jsonl and extraction_test.jsonl exactly")
TEST_TEMPLATE = {r["id"]: r["template"] for r in ref[60:180]}

# --- 3. The request your extractor sends, captured without a network call --
ext = importlib.import_module(a.extractor)
import aip.llm as L  # noqa: E402


class _Captured(Exception):
    pass


_seen: dict = {}


def _capture(messages, **kw):
    _seen["messages"] = messages
    raise _Captured


def served_messages(ticket: str) -> list[dict]:
    real = L.raw_call
    L.raw_call = _capture
    try:
        L.structured(f"Ticket:\n{ticket}", schema=ext.TicketRecordC, system=ext.SYSTEM_PROMPT,
                     tier="SMALL", max_tokens=700)
    except _Captured:
        pass
    finally:
        L.raw_call = real
    return _seen.pop("messages")


try:
    from litellm.litellm_core_utils.prompt_templates.factory import ollama_pt
except ImportError:  # same layout litellm 1.x produces; checked against it when present
    def ollama_pt(model, messages):
        out = ""
        for m in messages:
            role = {"system": "System", "user": "User", "assistant": "Assistant"}[m["role"]]
            out += f"### {role}:\n{m['content']}\n\n"
        return {"prompt": out, "images": []}


def to_example(row: dict) -> dict:
    msgs = served_messages(row["text"])
    g = row["gold"]
    answer = json.dumps({"evidence": row["evidence"], "category": g["category"],
                         "urgency": g["urgency"], "sentiment": g["sentiment"],
                         "product": g["product"], "language": g["language"]}, ensure_ascii=False)
    ext.TicketRecordC.model_validate_json(answer)          # every target passes the schema
    if a.format == "served":
        p = ollama_pt("ollama/x", msgs)
        prompt = p["prompt"] if isinstance(p, dict) else p
        convo = [{"role": "user", "content": prompt}]
    else:
        convo = msgs
    return {"messages": convo + [{"role": "assistant", "content": answer}]}


# --- 4. Generate, check, write ---------------------------------------------
holdout = {int(x) for x in a.holdout_templates.split(",") if x.strip()}
need = a.n_train + a.n_valid


def masked(t: str) -> str:
    """A ticket with names, numbers and e-mail addresses masked, case and spacing folded."""
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<EMAIL>", t)
    t = re.sub(r"\d+", "<N>", t)
    for nm in MT.FIRST + MT.LAST:
        t = t.replace(nm, "<NAME>")
    return " ".join(t.lower().split())


evals = {}
for split in ("dev", "test", "blind"):
    p = M1 / f"data/eval/extraction_{split}.jsonl"
    if p.exists():
        evals[split] = read_jsonl(p)
verbatim = {r["input"] for rs in evals.values() for r in rs}
near_set = {masked(r["input"]) for rs in evals.values() for r in rs}

candidates = generate(a.seed, need * 3, id_prefix="F")
n_verbatim = sum(r["text"] in verbatim for r in candidates)
n_near = sum(masked(r["text"]) in near_set for r in candidates)
pool = [r for r in candidates
        if r["template"] not in holdout and masked(r["text"]) not in near_set][:need]
assert len(pool) == need, len(pool)
assert not any(r["text"] in verbatim or masked(r["text"]) in near_set for r in pool)
train, valid = pool[: a.n_train], pool[a.n_train:]

out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
for name, rows in (("train", train), ("valid", valid)):
    with (out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(to_example(r), ensure_ascii=False) + "\n")

sha = {n: hashlib.sha256((out / f"{n}.jsonl").read_bytes()).hexdigest()[:16] for n in ("train", "valid")}
test_tpl = Counter(TEST_TEMPLATE.values())
manifest = {
    "seed": a.seed, "module1_seed": MT.SEED, "format": a.format, "extractor": a.extractor,
    "n_train": len(train), "n_valid": len(valid),
    "holdout_templates": sorted(holdout),
    "test_tickets_from_holdout_templates": sum(test_tpl[k] for k in holdout),
    "train_language": dict(Counter(r["gold"]["language"] for r in train)),
    "train_category": dict(Counter(r["gold"]["category"] for r in train)),
    "train_urgency": dict(sorted(Counter(r["gold"]["urgency"] for r in train).items())),
    "candidates_generated": len(candidates),
    "candidates_verbatim_in_dev_test_blind": n_verbatim,
    "candidates_same_as_an_eval_ticket_after_masking": n_near,
    "kept_overlap_verbatim_or_masked": 0,
    "templates_in_train": len({r["template"] for r in train}),
    "sha256_16": sha,
    "test_id_to_template": TEST_TEMPLATE,
}
(out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
print(json.dumps({k: v for k, v in manifest.items() if k != "test_id_to_template"}, indent=1,
                 ensure_ascii=False))
print(f"""
Note. No training ticket appears in dev, test or blind, verbatim or with names, numbers
and e-mails masked ({n_near} of {len(candidates)} candidates were dropped for the second
reason). But Module 1's generator has {len(MT.BODIES)} body templates, and every test ticket
is one of them plus noise, so every training ticket shares a template with test tickets.
This is in-distribution fine-tuning: your own queue's past tickets, scored on its future
ones. It says nothing about phrasings the model has never seen -- for that, train with
--holdout-templates and score the held-out templates separately.
wrote {out}/train.jsonl ({len(train)}), valid.jsonl ({len(valid)}), manifest.json""")
