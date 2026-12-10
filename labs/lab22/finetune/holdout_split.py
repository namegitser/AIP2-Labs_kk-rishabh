#!/usr/bin/env python3
"""Score harness per-ticket results separately on test tickets whose template the
holdout model saw in training and on those whose template it never saw.  PROVIDED.

    python3 holdout_split.py train_set_holdout/manifest.json results/X_tickets.json ...
"""
import json
import statistics
import sys
from pathlib import Path

man = json.loads(Path(sys.argv[1]).read_text())
held = set(man["holdout_templates"])
tpl = man["test_id_to_template"]
print(f"held-out templates {sorted(held)}: {sum(t in held for t in tpl.values())} of {len(tpl)} test tickets")
print("| model | seen field | seen record | unseen field | unseen record | unseen urgency | unseen sentiment | unseen category |")
print("|---|---|---|---|---|---|---|---|")
for p in sys.argv[2:]:
    rows = json.loads(Path(p).read_text())
    out = {}
    for name, keep in (("seen", lambda t: t not in held), ("unseen", lambda t: t in held)):
        rs = [r for r in rows if keep(tpl[r["id"]])]
        out[name] = {k: statistics.fmean(r["metrics"].get(k, 0.0) for r in rs)
                     for k in ("field_accuracy", "record_accuracy", "field.urgency",
                               "field.sentiment", "field.category")}
        out[name]["n"] = len(rs)
    s, u = out["seen"], out["unseen"]
    print(f"| {Path(p).stem.removesuffix('_tickets')} | {s['field_accuracy']:.3f} | {s['record_accuracy']:.3f} "
          f"| {u['field_accuracy']:.3f} | {u['record_accuracy']:.3f} | {u['field.urgency']:.3f} "
          f"| {u['field.sentiment']:.3f} | {u['field.category']:.3f} |")
