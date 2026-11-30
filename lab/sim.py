"""Narrative-competition simulator (SG cycle 2, amendment E). SYNTHETIC: never empirical evidence.

One narrative. Discrete steps t = 0..T-1 (think: 1 step = 1 minute).

Attention    A(t+1) = b * A(t) + shock(t),   shock = A0 at t = 0 (and optional second shock).
Creation     launches ~ Poisson(alpha * A(t)); token 0 exists at t = 0 (the first mover).
             Optionally one *canonical* token (q = 1) arrives at t = t_canon; all others q = 0.
Buyers       n ~ Poisson(kappa * A(t)); each spends `budget`. Types:
               snipers (share rho)   -> buy the newest token (speed edge, no information)
               focal   (share 1-rho) -> logit choice with utility beta*q_i + gamma*log1p(C_i) + delta*e_i
                                        (q canonical identity, C current capital = herding/visibility,
                                         e = earliness indicator for the first token)
Inventory    each step a fraction `sell_rate` of positions whose token's capital has risen by >= tp
             (relative to the buyer's entry capital) is sold; bundled supply share `bundle` of each
             new token is dumped at rate `bundle_rate` once capital exceeds `bundle_trigger`.
             Selling removes capital (sells take SOL out at the current level; simplified, no curve).
Outcome      per token: peak capital within its own first H steps (equal exposure, as in the data); winner = argmax peak (ties split).

Everything is deterministic given `seed`.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
import numpy as np


@dataclass
class Params:
    T: int = 240
    A0: float = 20.0
    b: float = 0.97
    second_shock_t: int = -1
    second_shock: float = 0.0
    alpha: float = 0.05
    kappa: float = 1.0
    budget: float = 0.5
    rho: float = 0.2
    beta: float = 0.0
    gamma: float = 1.0
    delta: float = 0.0
    t_canon: int = -1
    tp: float = 1.0
    sell_rate: float = 0.2
    bundle: float = 0.0
    bundle_rate: float = 0.1
    bundle_trigger: float = 5.0
    max_tokens: int = 400
    H: int = 60            # outcome window per token (steps from its own launch), mirrors the 1 h empirical window
    eta: float = 0.0       # copy-on-success: extra launch rate per unit of current max capital
    n_initial: int = 1        # tokens present at t=0 (control: all launch together -> exchangeable)
    stationary: bool = False  # attention constant at A0 (no decay): removes the timing advantage


def run(p: Params, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    A = 0.0
    C = [0.0] * p.n_initial; peak = [0.0] * p.n_initial; born = [0] * p.n_initial
    q = [0.0] * p.n_initial; bund = [0.0] * p.n_initial
    pos = []  # (token, amount, entry_capital)
    canon_idx = -1
    bought = 0.0; sold = 0.0
    for t in range(p.T):
        A = p.A0 if p.stationary else p.b * A + (p.A0 if t == 0 else 0.0) + (p.second_shock if t == p.second_shock_t else 0.0)
        # creation
        k = rng.poisson(p.alpha * A + p.eta * max(C)) if t > 0 else 0
        if t == p.t_canon:
            k = max(k, 1)
        for j in range(k):
            if len(C) >= p.max_tokens:
                break
            C.append(0.0); peak.append(0.0); born.append(t); bund.append(0.0)
            is_c = (t == p.t_canon and j == 0)
            q.append(1.0 if is_c else 0.0)
            if is_c:
                canon_idx = len(C) - 1
        Ca = np.array(C)
        # buyers
        n = rng.poisson(p.kappa * A)
        if n:
            types = rng.random(n) < p.rho
            ns = int(types.sum()); nf = n - ns
            bn = np.array(born); newest_set = np.flatnonzero(bn == bn.max())
            choices = list(rng.choice(newest_set, size=ns)) if ns else []   # ties broken at random
            if nf:
                e = np.zeros(len(C)); e[0] = 1.0
                u = p.beta * np.array(q) + p.gamma * np.log1p(Ca) + p.delta * e
                w = np.exp(u - u.max()); w /= w.sum()
                choices += list(rng.choice(len(C), size=nf, p=w))
            for i in choices:
                pos.append([i, p.budget, C[i]])
                C[i] += p.budget; bought += p.budget
        # inventory pressure: take-profit sellers
        keep = []
        for ps in pos:
            i, amt, c0 = ps
            if C[i] >= (1 + p.tp) * max(c0, 1e-9) and rng.random() < p.sell_rate:
                out = min(amt * C[i] / max(c0 + amt, 1e-9), C[i])
                C[i] -= out; sold += out
            else:
                keep.append(ps)
        pos = keep
        # bundle dumping
        if p.bundle > 0:
            for i in range(len(C)):
                if C[i] >= p.bundle_trigger and bund[i] < p.bundle:
                    d = min(p.bundle_rate * p.bundle, p.bundle - bund[i]) * C[i]
                    d = min(d, C[i]); C[i] -= d; sold += d; bund[i] += p.bundle_rate * p.bundle
        for i in range(len(C)):
            if t - born[i] < p.H:
                peak[i] = max(peak[i], C[i])
    pk = np.array(peak)
    mx = pk.max()
    winners = np.flatnonzero(pk == mx) if mx > 0 else np.arange(len(pk))
    w = np.zeros(len(pk)); w[winners] = 1.0 / len(winners)
    s = pk / pk.sum() if pk.sum() > 0 else np.full(len(pk), 1 / len(pk))
    return dict(N=len(pk), first_win=float(w[0]), null=1.0 / len(pk),
                canon_win=float(w[canon_idx]) if canon_idx >= 0 else None,
                hhi=float((s ** 2).sum()), total_peak=float(pk.sum()), max_peak=float(mx),
                bought=bought, sold=sold, final_capital=float(sum(C)))


def experiment(p: Params, seeds=range(200)) -> dict:
    rs = [run(p, s) for s in seeds]
    keep = [r for r in rs if r["N"] >= 5]
    f = lambda k: float(np.mean([r[k] for r in keep])) if keep else None
    cw = [r["canon_win"] for r in keep if r["canon_win"] is not None]
    return dict(params=asdict(p), runs=len(rs), runs_N_ge_5=len(keep), mean_N=f("N"),
                first_win=f("first_win"), null=f("null"), excess_first=(f("first_win") - f("null")) if keep else None,
                canon_win=float(np.mean(cw)) if cw else None, hhi=f("hhi"), total_peak=f("total_peak"))
