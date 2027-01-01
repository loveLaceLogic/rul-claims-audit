"""Check the verifier: valid answers must pass and wrong answers must fail.

    python3 tools/run_controls.py

Needs only Python 3.12. Spoiler: the controls reveal the answers.
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parents[1] / "tasks/prognostics/rul-claims-audit"
TMP = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, TASK / "solution/solve.py", TASK / "environment/data", TMP / "oracle"], check=True)
ORACLE = json.loads((TMP / "oracle/audit.json").read_text())


def score(content):
    path = TMP / "audit.json"
    path.unlink(missing_ok=True)
    if content is not None:
        path.write_text(content if isinstance(content, str) else json.dumps(content))
    subprocess.run([sys.executable, TASK / "tests/verify.py", path, TASK / "tests/reference.json", TMP / "logs"], check=True)
    return int((TMP / "logs/reward.txt").read_text())


def changed(edit):
    answer = copy.deepcopy(ORACLE)
    edit(answer)
    return answer


def claim(a, cid, name, **new):
    a["candidates"][cid]["claims"][name].update(new)


def trust_claims(a):
    for cid, c in a["candidates"].items():
        shown = json.loads((TASK / f"environment/data/candidates/{cid}/claims.json").read_text())["claims"]
        for name, x in c["claims"].items():
            x.update(verdict="supported", value=shown[name], evidence=[])
        c["eligible"] = True
    a["recommended_candidate"] = "C1"


def other_valid_format(a):
    for cid, c in a["candidates"].items():
        for name, x in c["claims"].items():
            x["note"] = "extra keys are allowed"
            if x["value"] is not None:
                x["value"] = float(x["value"])
            if x["evidence"]:
                x["evidence"] = ["/app/data/" + x["evidence"][0], "review_policy.md"]


def recommend(cid):
    return lambda a: a.update(recommended_candidate=cid)


VALID = {
    "reference solution": ORACLE,
    "floats, absolute paths, extra keys": changed(other_valid_format),
    "RMSE off by 0.01 from rounding": changed(lambda a: claim(a, "C5", "test_rmse", value=15.77)),
    "alerts.csv cited for wrong HIGH count": changed(lambda a: claim(a, "C1", "high_priority_engines", evidence=["candidates/C1/alerts.csv"])),
    "candidates in reverse order": {**ORACLE, "candidates": dict(reversed(ORACLE["candidates"].items()))},
}
WRONG = {
    "no output file": None,
    "not JSON": "the best model is C6",
    "JSON list": [],
    "believes every claim": changed(trust_claims),
    "picks lowest claimed RMSE": changed(recommend("C4")),
    "picks fewest claimed late predictions": changed(recommend("C1")),
    "picks best score despite shared engines": changed(recommend("C2")),
    "picks lowest RMSE among eligible": changed(recommend("C3")),
    "misses shared engines": changed(lambda a: (claim(a, "C2", "shared_engines", verdict="supported", value=0), a["candidates"]["C2"].update(eligible=True))),
    "flags the clean candidate": changed(lambda a: claim(a, "C3", "shared_engines", verdict="contradicted", value=100, evidence=["candidates/C3/training_windows.csv"])),
    "scores training engines as the fleet": changed(lambda a: claim(a, "C4", "test_rmse", verdict="supported", value=13.3, evidence=[])),
    "uses uncapped RUL": changed(lambda a: claim(a, "C5", "test_rmse", verdict="supported", value=16.28, evidence=[])),
    "counts windows as engines": changed(lambda a: claim(a, "C6", "engines_alerted", verdict="supported", value=10196, evidence=[])),
    "disqualifies a candidate for bad alerts": changed(lambda a: a["candidates"]["C6"].update(eligible=False)),
    "keeps the claimed value": changed(lambda a: claim(a, "C1", "late_predictions", value=8)),
    "right verdict, no evidence": changed(lambda a: claim(a, "C1", "late_predictions", evidence=[])),
    "evidence from another candidate": changed(lambda a: claim(a, "C1", "late_predictions", evidence=["candidates/C2/predictions.csv"])),
    "one candidate missing": changed(lambda a: a["candidates"].pop("C3")),
    "null for a checkable value": changed(lambda a: claim(a, "C3", "late_predictions", value=None)),
    "true instead of a number": changed(lambda a: claim(a, "C3", "shared_engines", value=False)),
}

failed = 0
for group, want in ((VALID, 1), (WRONG, 0)):
    for name, answer in group.items():
        got = score(answer)
        failed += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} expected {want}, got {got}: {name}")
print(f"\n{len(VALID) + len(WRONG) - failed} of {len(VALID) + len(WRONG)} controls behaved as expected")
sys.exit(bool(failed))
