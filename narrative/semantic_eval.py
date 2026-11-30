"""Tracker v0.2 semantic layer evaluation (spec LT-cycle1 §3). theta chosen on the dev set (cycle-2 pairs),
then frozen and applied once to the blind-labelled test set."""
import json, numpy as np, pandas as pd
from meme.topics import minilm_embedder
POS, NEG = {"copy", "alias", "abbreviation"}, {"generic", "ticker_collision"}
emb = minilm_embedder()
def scores(df):
    a = (df.a_name.fillna("") + " " + df.a_sym.fillna("")).tolist(); b = (df.b_name.fillna("") + " " + df.b_sym.fillna("")).tolist()
    A, Bv = emb(a), emb(b); return (A * Bv).sum(1)
dev = pd.read_csv("narrative/annotation/pairs_v1_labelled.csv"); dev = dev[dev.label.isin(POS | NEG)].copy()
dev["s"] = scores(dev); dev["y"] = dev.label.isin(POS).astype(int)
best = None
for th in np.round(np.arange(0.2, 0.96, 0.01), 2):
    pr = dev.s >= th; tp = (pr & (dev.y == 1)).sum(); fp = (pr & (dev.y == 0)).sum(); fn = (~pr & (dev.y == 1)).sum()
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0
    if best is None or f1 > best[1]: best = (float(th), f1)
th = best[0]
te = pd.read_csv("narrative/annotation/pairs_v02_test_labelled.csv"); amb = int((te.label == "ambiguous").sum())
te = te[te.label.isin(POS | NEG)].copy(); te["s"] = scores(te); te["y"] = te.label.isin(POS).astype(int)
pr = te.s >= th
res = dict(theta=th, dev_f1=round(best[1], 3), dev_n=len(dev), test_n=len(te), test_ambiguous_excluded=amb,
           v02_lexical_precision=round(float(te.y.mean()), 3),
           semantic_precision=round(float(te.y[pr].mean()), 3) if pr.any() else None,
           semantic_recall=round(float(pr[te.y == 1].mean()), 3), semantic_kept_share=round(float(pr.mean()), 3),
           false_kept=te[pr & (te.y == 0)][["a_name", "b_name", "s"]].round(3).to_dict("records"),
           true_dropped=te[~pr & (te.y == 1)][["a_name", "b_name", "s"]].round(3).to_dict("records"))
json.dump(res, open("narrative/annotation/semantic_eval_v02.json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
