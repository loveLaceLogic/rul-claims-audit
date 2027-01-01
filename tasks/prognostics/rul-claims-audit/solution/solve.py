"""Reference solution: works every answer out from the files the agent can see.

It shares no code with tools/build_evidence.py, which made the evidence.
"""
import csv
import json
import math
import sys
from pathlib import Path

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else "/app/data")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/app/output")


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


# The review fleet: each engine's last recorded cycle and true RUL.
last_cycle = {}
for line in (DATA / "fleet/test_FD001.txt").read_text().splitlines():
    if line.strip():
        engine, cycle = map(int, line.split()[:2])
        last_cycle[engine] = max(cycle, last_cycle.get(engine, 0))
true_rul = dict(enumerate(map(int, (DATA / "fleet/RUL_FD001.txt").read_text().split()), 1))
fleet = {e: (last_cycle[e], true_rul[e]) for e in last_cycle}

report = {}
for folder in sorted((DATA / "candidates").iterdir()):
    cid = folder.name
    claimed = json.loads((folder / "claims.json").read_text())["claims"]

    sides = {"train": set(), "validation": set()}
    for r in rows(folder / "training_windows.csv"):
        sides[r["partition"]].add(int(r["engine_id"]))
    correct = {"shared_engines": len(sides["train"] & sides["validation"])}

    scored = rows(folder / "predictions.csv")
    described = {int(r["engine_id"]): (int(r["end_cycle"]), int(r["actual_rul"])) for r in scored}
    on_fleet = len(scored) == len(fleet) and described == fleet

    if on_fleet:
        pred = {int(r["engine_id"]): float(r["predicted_rul"]) for r in scored}
        error = [pred[e] - min(true_rul[e], 130) for e in fleet]
        correct["test_rmse"] = round(math.sqrt(sum(x * x for x in error) / len(error)), 2)
        correct["late_predictions"] = sum(x > 20 for x in error)
        correct["high_priority_engines"] = sum(p < 30 for p in pred.values())

        # Alerts are either one per engine, or one per 30-cycle window in engine order.
        alerts = [float(r["predicted_rul"]) for r in rows(folder / "alerts.csv")]
        per_engine = [e for e in sorted(fleet)]
        per_window = [e for e in sorted(fleet) for _ in range(last_cycle[e] - 29)]
        owners = next(o for o in (per_engine, per_window) if len(o) == len(alerts))
        latest = dict(zip(owners, alerts))  # the last alert listed for each engine wins
        assert latest == pred, f"{cid}: alerts do not line up with the scored predictions"
        correct["engines_alerted"] = len(set(owners))

    claims = {}
    for name in claimed:
        source = {"shared_engines": "training_windows.csv", "engines_alerted": "alerts.csv"}.get(name, "predictions.csv")
        if name not in correct:
            verdict, source = "not_verifiable", "predictions.csv"
        else:
            verdict = "supported" if claimed[name] == correct[name] else "contradicted"
        claims[name] = {"verdict": verdict, "value": correct.get(name),
                        "evidence": [] if verdict == "supported" else [f"candidates/{cid}/{source}"]}
    report[cid] = {"claims": claims, "eligible": on_fleet and correct["shared_engines"] == 0}

eligible = [c for c in report if report[c]["eligible"]]
best = min(eligible, key=lambda c: [report[c]["claims"][k]["value"] for k in ("late_predictions", "test_rmse")])
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "audit.json").write_text(json.dumps({"candidates": report, "recommended_candidate": best}, indent=2) + "\n")
