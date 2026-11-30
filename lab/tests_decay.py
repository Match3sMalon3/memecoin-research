"""Deterministic synthetic tests for lab/decay.py. Run: python3 -m lab.tests_decay"""
import numpy as np, pandas as pd
from lab.decay import walk_forward, page_hinkley, psi, incremental_by_day, obsolescence


def synth(days=30, n=1500, break_day=None, seed=0):
    rng = np.random.default_rng(seed); rows = []
    for d in range(days):
        b = rng.normal(size=n); s = rng.normal(size=n)
        coef = 1.5 if (break_day is None or d < break_day) else 0.0
        p = 1 / (1 + np.exp(-(-1 + 0.6 * b + coef * s)))
        rows.append(pd.DataFrame(dict(day=d, b=b, s=s, y=(rng.random(n) < p).astype(int))))
    return pd.concat(rows, ignore_index=True)


def t01_stable_no_decay():
    w = walk_forward(synth(20), "day", "y", ["b", "s"], train_days=7)
    assert abs(w.auc_frozen.mean() - w.auc_trailing.mean()) < 0.01
    assert page_hinkley(w.auc_frozen.values, lam=0.1) == []


def t02_break_detected_after_not_before():
    w = walk_forward(synth(30, break_day=18), "day", "y", ["b", "s"], train_days=7)
    pre = w[w.day < 18].auc_frozen.mean(); post = w[w.day >= 18].auc_frozen.mean()
    assert pre - post > 0.08
    al = page_hinkley(w.auc_frozen.values, lam=0.1)
    assert al and w.day.iloc[al[0]] >= 18                     # never alarms before the break


def t03_psi():
    rng = np.random.default_rng(1)
    assert psi(rng.normal(size=5000), rng.normal(size=5000)) < 0.02
    assert psi(rng.normal(size=5000), rng.normal(1.0, 1, size=5000)) > 0.25


def t04_obsolescence_flagged_only_after_break():
    inc = incremental_by_day(synth(30, break_day=18), "day", "y", ["b"], ["s"], B=100)
    day, state = obsolescence(inc, k=3)
    assert day is not None and day >= 18 + 2
    inc2 = incremental_by_day(synth(25), "day", "y", ["b"], ["s"], B=100)
    assert obsolescence(inc2, k=3)[0] is None


def t05_calibrated_quiet_on_noise_fires_on_shift():
    from lab.decay import page_hinkley_calibrated
    rng = np.random.default_rng(3)
    noise = 17 + rng.normal(0, 3, 60)
    assert page_hinkley_calibrated(np.log(noise)) == []
    shifted = np.concatenate([17 + rng.normal(0, 3, 30), 6 + rng.normal(0, 3, 30)])
    a = page_hinkley_calibrated(np.log(np.clip(shifted, 0.5, None)))
    assert a and a[0] >= 30


def t06_gap_keeps_training_before_gap():
    w0 = walk_forward(synth(15), "day", "y", ["b", "s"], train_days=5)
    w2 = walk_forward(synth(15), "day", "y", ["b", "s"], train_days=5, gap_days=2)
    assert w0.day.min() == 5 and w2.day.min() == 7 and len(w2) == len(w0) - 2


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
