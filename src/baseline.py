"""Baseline intrusion detection for CubeSat telemetry.

What this file is for
---------------------
This is the first model for the project, and it's here as a reference point. Later
models (including whatever ends up on the Raspberry Pi) get compared against these
numbers. It's written for the data we have right now, which is one recording per
class, so expect it to change as more runs come in.

What it does, in order
----------------------
1. Loads Data/features_dataset.csv. Each row is a 20 second window of telemetry
   summarised as mean/std/min/max/count per field, labelled normal, eps_abuse,
   adcs_abuse or command_flood.
2. Cleans the features (clean() and strict()). It drops columns that never change,
   turns cumulative counters into "how much did this go up in the window", and
   removes anything that only tells you which run or what time it is (timestamps,
   GPS time, orbit position). Without that last step the model scores 100% by
   reading a timestamp, which is meaningless.
3. Splits each run by time: first 70% of windows to train, last 30% to test.
   No shuffling, because neighbouring windows are near duplicates.
4. Runs three experiments:
   a. Supervised 4-class models (decision tree, random forest, logistic
      regression), plus a random forest limited to its top 5/10/20 features to
      see how small the model can get.
   b. Unseen attack test. Train attack-vs-normal on two attacks, test on the
      third, to see if the model catches attacks it wasn't trained on.
   c. Anomaly detection trained on normal data only (isolation forest and a
      max z-score), which is how a real IDS would have to work.
5. Writes results.json (all the numbers) and report.txt (per-class reports,
   confusion matrices and the decision tree's rules) to the output folder.

Usage
-----
    python src/baseline.py Data/features_dataset.csv results/
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (classification_report, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

SEED = 0
TRAIN_FRAC = 0.7  # chronological split inside each run
STRICT = True  # drop run-fingerprint features (see strict())

# Fields that encode time or position along the orbit. They identify *which run / when*,
# not *whether an attack is happening*, so a model would cheat with them.
DROP_FIELD = re.compile(r"^(ECEF_[XYZ]|VEL_[XYZ]|LAT|LON|ALT|WEEK|FRACTIONS|SECONDS.*|SUBSECS|"
                        r"CCSDS_.*|TIME_TICS|.*SECONDSMET.*|.*SUBSECSMET.*|.*STCF.*|.*LEAPS.*)$")
# Cumulative counters: replace absolute level with change inside the window.
COUNTER_FIELD = re.compile(r"(COUNT|COUNTER|CNT|TICS|PASS)", re.I)


def load(path):
    """Read the feature CSV and split it into labels/metadata and the feature matrix."""
    df = pd.read_csv(path).sort_values(["run", "win_start"]).reset_index(drop=True)
    meta = df[["win_start", "label", "run"]]
    X = df.drop(columns=["win_start", "label", "run"])
    return meta, X


def clean(X):
    """Drop orbit/time fields, turn counters into per-window deltas, drop constant columns."""
    cols = {}
    fields = {}
    for c in X.columns:
        parts = c.split("__")
        if len(parts) == 2:  # packet__count
            cols[c] = X[c]
            continue
        pkt, field, stat = parts
        fields.setdefault((pkt, field), {})[stat] = X[c]
    for (pkt, field), stats in fields.items():
        if DROP_FIELD.match(field):
            continue
        if COUNTER_FIELD.search(field) and "max" in stats and "min" in stats:
            cols[f"{pkt}__{field}__delta"] = stats["max"] - stats["min"]
        else:
            for s, v in stats.items():
                cols[f"{pkt}__{field}__{s}"] = v
    out = pd.DataFrame(cols).fillna(0.0)
    return out.loc[:, out.nunique() > 1]


def strict(X, meta):
    """Remove features that fingerprint a run instead of describing behaviour:
    timestamps (…TIME…), opaque event-app payload bytes (APPDATA_n), and anything
    that never changes inside a run (with one run per class these are pure run IDs)."""
    keep = [c for c in X.columns if not re.search(r"TIME|SECONDS|GPS_WEEK|APPDATA", c.upper())]
    X = X[keep]
    within = X.groupby(meta.run.values).nunique().max()
    return X.loc[:, within > 1]


def chrono_split(meta):
    """Return a mask that is True for the first TRAIN_FRAC of windows in each run."""
    train = np.zeros(len(meta), bool)
    for run, idx in meta.groupby("run").groups.items():
        idx = np.array(sorted(idx, key=lambda i: meta.win_start[i]))
        train[idx[: int(len(idx) * TRAIN_FRAC)]] = True
    return train


def binary_metrics(y_true, y_pred, score=None):
    """Attack-vs-normal precision, recall, F1, false alarm rate and (if scores given) ROC AUC."""
    m = dict(precision=precision_score(y_true, y_pred, zero_division=0),
             recall=recall_score(y_true, y_pred, zero_division=0),
             f1=f1_score(y_true, y_pred, zero_division=0),
             false_alarm_rate=float(((y_pred == 1) & (y_true == 0)).sum() / max((y_true == 0).sum(), 1)))
    if score is not None and len(set(y_true)) == 2:
        m["roc_auc"] = roc_auc_score(y_true, score)
    return {k: round(float(v), 3) for k, v in m.items()}


def main(path, outdir):
    """Run every experiment described at the top of the file and save the results."""
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    meta, Xraw = load(path)
    X = clean(Xraw)
    if STRICT:
        X = strict(X, meta)
    y_cls = meta.label.values
    y_bin = (y_cls != "normal").astype(int)
    tr = chrono_split(meta)
    te = ~tr
    res = {"n_windows": len(X), "n_raw_features": Xraw.shape[1], "n_clean_features": X.shape[1],
           "train_windows": int(tr.sum()), "test_windows": int(te.sum()),
           "label_counts": meta.label.value_counts().to_dict()}
    report = []

    # ---------- 1. supervised models, chronological split ----------
    models = {
        "decision_tree_d4": DecisionTreeClassifier(max_depth=4, class_weight="balanced", random_state=SEED),
        "random_forest_50": RandomForestClassifier(n_estimators=50, max_depth=8, class_weight="balanced",
                                                   random_state=SEED, n_jobs=-1),
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(
            max_iter=5000, C=0.1, class_weight="balanced")),
    }
    res["supervised_multiclass"] = {}
    for name, m in models.items():
        m.fit(X[tr], y_cls[tr])
        p = m.predict(X[te])
        res["supervised_multiclass"][name] = {
            "macro_f1": round(f1_score(y_cls[te], p, average="macro"), 3),
            "binary_from_multiclass": binary_metrics(y_bin[te], (p != "normal").astype(int)),
        }
        report.append(f"=== {name} (4-class, chronological 70/30) ===\n"
                      + classification_report(y_cls[te], p, digits=3)
                      + "labels: " + str(sorted(set(y_cls))) + "\n"
                      + str(confusion_matrix(y_cls[te], p, labels=sorted(set(y_cls)))) + "\n")
        if name == "decision_tree_d4":
            report.append("Tree rules:\n" + export_text(m, feature_names=list(X.columns)) + "\n")
            used = X.columns[m.feature_importances_ > 0]
            res["decision_tree_d4_features_used"] = list(used)
    rf = models["random_forest_50"]
    imp = pd.Series(rf.feature_importances_, X.columns).sort_values(ascending=False)
    res["rf_top_features"] = imp.head(20).round(4).to_dict()

    # small feature budget (what fits comfortably on a Pi / microcontroller)
    res["rf_top_k"] = {}
    for k in (5, 10, 20):
        cols = imp.index[:k]
        m = RandomForestClassifier(n_estimators=50, max_depth=8, class_weight="balanced",
                                   random_state=SEED, n_jobs=-1).fit(X.loc[tr, cols], y_cls[tr])
        p = m.predict(X.loc[te, cols])
        res["rf_top_k"][k] = round(f1_score(y_cls[te], p, average="macro"), 3)

    # ---------- 2. unseen-attack test: train binary on normal + 2 attacks, test on 3rd ----------
    res["leave_one_attack_out"] = {}
    attacks = sorted(set(y_cls) - {"normal"})
    for held in attacks:
        trm = tr & (y_cls != held)
        tem = te & ((y_cls == held) | (y_cls == "normal"))
        m = RandomForestClassifier(n_estimators=50, max_depth=8, class_weight="balanced",
                                   random_state=SEED, n_jobs=-1).fit(X[trm], y_bin[trm])
        s = m.predict_proba(X[tem])[:, 1]
        res["leave_one_attack_out"][held] = binary_metrics(y_bin[tem], (s >= 0.5).astype(int), s)

    # ---------- 3. anomaly detection: train on normal only ----------
    normal_tr = tr & (y_cls == "normal")
    scaler = StandardScaler().fit(X[normal_tr])
    Z = pd.DataFrame(scaler.transform(X), columns=X.columns).replace([np.inf, -np.inf], 0).fillna(0)
    sd = X[normal_tr].std()
    flat = sd[sd == 0].index  # features constant during normal training: any change is suspicious
    Z[flat] = (X[flat] != X.loc[normal_tr, flat].iloc[0]).astype(float) * 10

    detectors = {}
    iso = IsolationForest(n_estimators=100, random_state=SEED).fit(Z[normal_tr])
    detectors["isolation_forest"] = -iso.score_samples(Z)
    detectors["max_abs_zscore"] = np.clip(Z.abs().max(axis=1).values, 0, 1e6)

    rate_cols = [c for c in X.columns if c.endswith("__count") or c.endswith("__delta")]
    zr = Z[rate_cols]
    detectors["max_abs_zscore_rates_only"] = np.clip(zr.abs().max(axis=1).values, 0, 1e6)
    res["n_rate_features"] = len(rate_cols)

    res["anomaly_detection"] = {}
    for name, score in detectors.items():
        thr = np.quantile(score[normal_tr], 0.99)  # threshold = 99th pct of normal training scores
        pred = (score > thr).astype(int)
        r = {"overall": binary_metrics(y_bin[te], pred[te], score[te])}
        for a in attacks:
            msk = te & ((y_cls == a) | (y_cls == "normal"))
            r[a] = binary_metrics(y_bin[msk], pred[msk], score[msk])
        res["anomaly_detection"][name] = r

    (outdir / "results.json").write_text(json.dumps(res, indent=2, default=str))
    (outdir / "report.txt").write_text("\n".join(report))
    print(json.dumps(res, indent=2, default=str))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
