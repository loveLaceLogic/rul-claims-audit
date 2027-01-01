"""Build the agent-visible evidence and the verifier reference for the RUL claims audit.

Run from any folder (needs numpy, pandas, torch, joblib, scikit-learn):

    python tools/build_evidence.py --project PATH_TO_aerospace-rul-prediction --old PATH_TO_OLD_CHECKOUT

--project is a checkout of the project at the corrected version, and --old is a
checkout of commit 67740e1, before the corrections. Spoiler: this file shows
which flaw is in which package. It is never copied into a task container.
"""
import argparse
import csv
import json
import shutil
import sys
from pathlib import Path

import joblib
import numpy as np
import torch
from sklearn.model_selection import train_test_split
from torch.utils.data import random_split

TASK = Path(__file__).resolve().parents[1] / "tasks/prognostics/rul-claims-audit"
CAP, LATE, HIGH, MEDIUM, SEQ, SEED = 130, 20, 30, 75, 30, 42


def write_csv(path, header, rows):
    with path.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--old", type=Path, required=True)
    a = ap.parse_args()
    sys.path.insert(0, str(a.project.resolve()))
    import src.predictors as P
    from src.preprocess import (FEATURE_COLS, last_windows, load_data, load_test_truth,
                                scale_features, split_by_engine)

    train = load_data(a.project / "data/train_FD001.txt")
    test = load_data(a.project / "data/test_FD001.txt")
    truth = load_test_truth(a.project / "data/RUL_FD001.txt").astype(int)
    last = test.groupby("unit")["cycle"].max()
    life = train.groupby("unit")["cycle"].max()

    def run(root, name, scaler, df, every_window=False):
        """Predict from one saved model. Returns engine, end cycle, predicted RUL."""
        P.MODELS_DIR = root / "models"
        model = P.load_model(name, len(FEATURE_COLS))
        df, _ = scale_features(df, FEATURE_COLS, joblib.load(P.MODELS_DIR / scaler))
        if not every_window:
            X, units, cycles = last_windows(df, FEATURE_COLS)
        else:
            X, units, cycles = [], [], []
            for unit, g in df.groupby("unit"):
                values = g[FEATURE_COLS].values
                for i in range(len(g) - SEQ + 1):
                    X.append(values[i:i + SEQ])
                    units.append(unit)
                    cycles.append(int(g["cycle"].iloc[i + SEQ - 1]))
            X = np.array(X, dtype=np.float32)
        return units, cycles, np.round(P.predict(name, model, X).astype(float), 4)

    # Every 30-cycle training window, in the order both project versions build them.
    windows = [(u, c) for u in life.index for c in range(SEQ, life[u] + 1)]
    _, val_df = split_by_engine(train, 0.2, SEED)
    val_engines = set(val_df["unit"])
    by_engine = {i for i, (u, _) in enumerate(windows) if u in val_engines}

    def torch_split():
        n_val = int(len(windows) * 0.2)
        torch.manual_seed(SEED)
        return set(random_split(range(len(windows)), [len(windows) - n_val, n_val])[1].indices)

    def sklearn_split():
        return set(train_test_split(np.arange(len(windows)), test_size=0.2, random_state=SEED)[1].tolist())

    def metrics(pred, actual, cap=CAP):
        d = pred - (np.minimum(actual, cap) if cap else actual)
        return {"rmse": round(float(np.sqrt(np.mean(d ** 2))), 2), "late": int((d > LATE).sum()),
                "early": int((d < -LATE).sum())}

    def priority(p, high=HIGH, medium=MEDIUM):
        return "HIGH" if p < high else "MEDIUM" if p < medium else "LOW"

    env = TASK / "environment/data"
    shutil.rmtree(env / "candidates", ignore_errors=True)
    (env / "fleet").mkdir(parents=True, exist_ok=True)
    for n in ("train_FD001.txt", "test_FD001.txt", "RUL_FD001.txt"):
        shutil.copy(a.project / "data" / n, env / "fleet" / n)

    # Training engines cut off partway through life: real predictions on the wrong engines.
    rng = np.random.default_rng(SEED)
    cut = {u: int(rng.integers(SEQ, life[u])) for u in life.index}
    seen_df = train[train["cycle"] <= train["unit"].map(cut)]
    seen_actual = np.array([life[u] - cut[u] for u in life.index])

    new, old, std = a.project, a.old, "scaler_fd001.joblib"
    specs = {
        "C1": dict(root=new, model="LSTM", scaler=std, val=by_engine, early_as_late=True, cutoffs=(108, 111)),
        "C2": dict(root=old, model="LinearRegression", scaler=std, val=sklearn_split()),
        "C3": dict(root=new, model="LinearRegression", scaler=std, val=by_engine),
        "C4": dict(root=new, model="GRU", scaler=std, val=by_engine, training_engines=True),
        "C5": dict(root=old, model="GRU", scaler="gru_scaler_fd001.joblib", val=torch_split(), uncapped=True),
        "C6": dict(root=new, model="SimpleRNN", scaler=std, val=by_engine, window_alerts=True),
    }
    reference = {"candidates": {}}
    for cid, s in specs.items():
        out = env / "candidates" / cid
        out.mkdir(parents=True)
        on_train = s.get("training_engines", False)
        units, cycles, pred = run(s["root"], s["model"], s["scaler"], seen_df if on_train else test)
        actual = seen_actual if on_train else truth
        assert len(units) == 100 and (on_train or list(cycles) == list(last))

        write_csv(out / "training_windows.csv", ["engine_id", "end_cycle", "partition"],
                  [(u, c, "validation" if i in s["val"] else "train") for i, (u, c) in enumerate(windows)])
        write_csv(out / "predictions.csv", ["engine_id", "end_cycle", "predicted_rul", "actual_rul"],
                  [(int(u), int(c), f"{p:.4f}", int(t)) for u, c, p, t in zip(units, cycles, pred, actual)])

        cutoffs = s.get("cutoffs", (HIGH, MEDIUM))
        alert_pred = run(s["root"], s["model"], s["scaler"], test, True)[2] if s.get("window_alerts") else pred
        alerts = [(f"ENGINE_{i}", f"{p:.4f}", priority(p, *cutoffs)) for i, p in enumerate(alert_pred, 1)]
        write_csv(out / "alerts.csv", ["asset_id", "predicted_rul", "priority"], alerts)

        right, m = metrics(pred, actual), metrics(pred, actual, None if s.get("uncapped") else CAP)
        claimed = {
            "shared_engines": 0,
            "test_rmse": m["rmse"],
            "late_predictions": right["early"] if s.get("early_as_late") else right["late"],
            "engines_alerted": len(alerts),
            "high_priority_engines": sum(x[2] == "HIGH" for x in alerts),
        }
        (out / "claims.json").write_text(json.dumps({"candidate": cid, "claims": claimed}, indent=2) + "\n")

        val = {windows[i][0] for i in s["val"]}
        trn = {windows[i][0] for i in range(len(windows)) if i not in s["val"]}
        shared = len(val & trn)
        true_values = {"shared_engines": shared, "test_rmse": right["rmse"], "late_predictions": right["late"],
                       "engines_alerted": 100, "high_priority_engines": int((pred < HIGH).sum())}
        proof = {"shared_engines": ["training_windows.csv"], "test_rmse": ["predictions.csv"],
                 "late_predictions": ["predictions.csv"], "engines_alerted": ["alerts.csv"],
                 "high_priority_engines": ["predictions.csv", "alerts.csv"]}
        ref = {}
        for k, v in true_values.items():
            if on_train and k != "shared_engines":
                ref[k] = {"verdict": "not_verifiable", "value": None, "proof": ["predictions.csv"]}
            else:
                ref[k] = {"verdict": "supported" if v == claimed[k] else "contradicted", "value": v, "proof": proof[k]}
        reference["candidates"][cid] = {"claims": ref, "eligible": shared == 0 and not on_train}

    ok = [c for c, r in reference["candidates"].items() if r["eligible"]]
    rank = lambda c: tuple(reference["candidates"][c]["claims"][k]["value"] for k in ("late_predictions", "test_rmse"))
    reference["recommended_candidate"] = min(ok, key=rank)
    (TASK / "tests/reference.json").write_text(json.dumps(reference, indent=2) + "\n")
    for c, r in reference["candidates"].items():
        shown = json.loads((env / "candidates" / c / "claims.json").read_text())["claims"]
        print(c, "eligible" if r["eligible"] else "INELIGIBLE",
              {k: (shown[k], v["verdict"][:4], v["value"]) for k, v in r["claims"].items()})
    print("recommended:", reference["recommended_candidate"])


if __name__ == "__main__":
    main()
