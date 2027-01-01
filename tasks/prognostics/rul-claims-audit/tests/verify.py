"""Grade /app/output/audit.json. Reward is 1 only when every check passes.

reward.txt holds the binary reward. details.json holds per-check diagnostics,
which do not affect the reward. A bad submission scores 0. A fault in the
grader itself raises an error, so it is not recorded as a task failure.
"""
import json
import math
import sys
from pathlib import Path

CLAIMS = ("shared_engines", "test_rmse", "late_predictions", "engines_alerted", "high_priority_engines")
RMSE_TOLERANCE = 0.011  # allows for rounding in the second decimal place
MAX_BYTES = 1_000_000


def load_submission(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_BYTES:
            return {}
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def as_dict(value):
    return value if isinstance(value, dict) else {}


def value_ok(claim, got, want):
    if want is None:
        return got is None
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return False
    if isinstance(got, float) and not math.isfinite(got):
        return False
    return abs(got - want) <= RMSE_TOLERANCE if claim == "test_rmse" else got == want


def evidence_ok(candidate, got, want):
    if want["verdict"] == "supported":
        return True
    if not isinstance(got, list) or not 1 <= len(got) <= 3 or not all(isinstance(p, str) for p in got):
        return False
    paths = {p.removeprefix("./").removeprefix("/app/data/") for p in got}
    return any(f"candidates/{candidate}/{name}" in paths for name in want["proof"])


def grade(submission, reference):
    checks = {}
    candidates = as_dict(submission.get("candidates"))
    for cid, want in reference["candidates"].items():
        got = as_dict(candidates.get(cid))
        claims = as_dict(got.get("claims"))
        for claim in CLAIMS:
            g, w = as_dict(claims.get(claim)), want["claims"][claim]
            checks[f"{cid}.{claim}.verdict"] = g.get("verdict") == w["verdict"]
            checks[f"{cid}.{claim}.value"] = "value" in g and value_ok(claim, g["value"], w["value"])
            if w["verdict"] != "supported":
                checks[f"{cid}.{claim}.evidence"] = evidence_ok(cid, g.get("evidence"), w)
        checks[f"{cid}.eligible"] = got.get("eligible") is want["eligible"]
    checks["recommended_candidate"] = submission.get("recommended_candidate") == reference["recommended_candidate"]
    return checks


def main(output="/app/output/audit.json", reference="/tests/reference.json", logs="/logs/verifier"):
    checks = grade(load_submission(Path(output)), json.loads(Path(reference).read_text()))
    reward = int(all(checks.values()))
    logs = Path(logs)
    logs.mkdir(parents=True, exist_ok=True)
    (logs / "details.json").write_text(json.dumps(
        {"passed": sum(checks.values()), "total": len(checks), "checks": checks}, indent=2))
    (logs / "reward.txt").write_text(str(reward))
    return reward


if __name__ == "__main__":
    main(*sys.argv[1:])
