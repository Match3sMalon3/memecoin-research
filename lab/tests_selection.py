"""Tests for lab/selection_lab.py. Run: python3 -m lab.tests_selection"""
import numpy as np, pandas as pd
from lab.selection_lab import SelectionLab, NoTrade, TrailingLogit, Policy


def synth(days=20, n=800, flip=None, seed=0):
    rng = np.random.default_rng(seed); out = []
    for d in range(days):
        x = rng.normal(size=n); c = 2.0 if flip is None or d < flip else -2.0
        y = (rng.random(n) < 1 / (1 + np.exp(-(-2 + c * x)))).astype(int)
        out.append(pd.DataFrame(dict(mint=[f"{d}_{i}" for i in range(n)], t0=d * 86400 + np.arange(n), day=d, x=x, graduated=y)))
    return pd.concat(out, ignore_index=True)


class Peek(Policy):
    name = "peek"
    def decide(self, info):
        assert "graduated" not in info.columns                       # the lab never shows outcomes
        return np.ones(len(info), bool)


def t01_blind():
    SelectionLab(synth(3)).run(Peek())


def t02_no_trade_selects_nothing():
    r, _ = SelectionLab(synth(3)).run(NoTrade())
    assert r.selected.sum() == 0


def t03_learning_uses_only_past_days():
    r, _ = SelectionLab(synth(10)).run(TrailingLogit(["x"], days=3, q=0.1))
    assert r.selected.iloc[0] == 0 and r.lift.iloc[1:].mean() > 2


def t04_decay_alarm_after_flip_only():
    r, alarms = SelectionLab(synth(24, flip=12)).run(TrailingLogit(["x"], days=7, q=0.1), ph_lambda=0.5)
    assert alarms and min(alarms) >= 12
    r2, a2 = SelectionLab(synth(24)).run(TrailingLogit(["x"], days=7, q=0.1), ph_lambda=0.5)
    assert a2 == []


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
