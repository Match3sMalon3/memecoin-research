"""Deterministic tests for lab/sim.py. Run: python3 -m lab.tests_sim"""
from lab.sim import Params, run, experiment


def t01_determinism():
    p = Params()
    assert run(p, 5) == run(p, 5)


def t02_conservation():
    for s in range(20):
        r = run(Params(bundle=0.3, tp=0.5, sell_rate=0.5), s)
        assert abs(r["final_capital"] - (r["bought"] - r["sold"])) < 1e-6
        assert r["final_capital"] >= -1e-9


def t03a_simultaneous_launch_is_exchangeable():
    # control: all tokens launch together, uniform choice -> first-win equals 1/N
    p = Params(stationary=True, gamma=0, beta=0, delta=0, rho=0, sell_rate=0, alpha=0, n_initial=10, T=60, H=60)
    e = experiment(p, range(400))
    assert abs(e["excess_first"]) < 0.04, e


def t03b_sequential_launch_alone_creates_first_mover():
    # SAME no-preference buyers, but tokens arrive over time: the first faces fewer rivals in its window.
    p = Params(stationary=True, gamma=0, beta=0, delta=0, rho=0, sell_rate=0, alpha=0.01, T=300, H=60)
    e = experiment(p, range(100))
    assert e["excess_first"] > 0.5, e      # crowding/timing confound, not preference


def t04_herding_concentrates_but_is_symmetric():
    # simultaneous launch: herding (gamma) raises concentration, but no token is favoured ex ante
    base = dict(stationary=True, beta=0, delta=0, rho=0, sell_rate=0, alpha=0, n_initial=10, T=60, H=60)
    lo = experiment(Params(gamma=0, **base), range(300))
    hi = experiment(Params(gamma=3, **base), range(300))
    assert hi["hhi"] > lo["hhi"] + 0.1, (lo["hhi"], hi["hhi"])
    assert abs(hi["excess_first"]) < 0.05, hi


def t05_canonical_late_arrival_wins_with_high_beta():
    p = Params(beta=6, gamma=0.5, t_canon=10, rho=0, sell_rate=0)
    e = experiment(p, range(80))
    assert e["canon_win"] > 0.5, e


def t06_sniper_ties_unbiased():
    p = Params(stationary=True, gamma=0, beta=0, rho=1.0, sell_rate=0, alpha=0, n_initial=10, T=60, H=60)
    e = experiment(p, range(300))
    assert abs(e["excess_first"]) < 0.05, e


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t0")]
if __name__ == "__main__":
    for t in TESTS:
        t(); print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
