"""Does narrative intelligence add predictive information beyond blockchain-only baselines?
Time-ordered split (train on earlier launches, test on later), fixed logistic models, paired
bootstrap of the AUC difference on the test set. No feature search: feature sets are inputs."""
from __future__ import annotations
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, log_loss
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline


def incremental_value(df, y, base_cols, narr_cols, time_col, train_frac=0.6, B=1000, seed=0):
    d = df.sort_values(time_col).reset_index(drop=True)
    cut = int(len(d) * train_frac)
    tr, te = d.iloc[:cut], d.iloc[cut:]
    res = {}
    preds = {}
    for name, cols in (("base", base_cols), ("base+narrative", base_cols + narr_cols)):
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
        m.fit(tr[cols].values, tr[y].values)
        p = m.predict_proba(te[cols].values)[:, 1]
        preds[name] = p
        res[name] = dict(auc=round(roc_auc_score(te[y], p), 4), logloss=round(log_loss(te[y], p), 4))
    rng = np.random.default_rng(seed)
    yt = te[y].values; diffs = []
    for _ in range(B):
        i = rng.integers(0, len(te), len(te))
        if yt[i].min() == yt[i].max():
            continue
        diffs.append(roc_auc_score(yt[i], preds["base+narrative"][i]) - roc_auc_score(yt[i], preds["base"][i]))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    res["delta_auc"] = round(res["base+narrative"]["auc"] - res["base"]["auc"], 4)
    res["delta_auc_ci"] = [round(lo, 4), round(hi, 4)]
    res["n_train"], res["n_test"] = len(tr), len(te)
    res["verdict"] = ("narrative adds information" if lo > 0 else
                      "narrative worse than baseline" if hi < 0 else "no demonstrated increment")
    return res
