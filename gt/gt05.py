"""GT-05 (spec docs/GT-05-spec.md, registered 2ddfd5e): does the GT-04 strategic reversal
survive constant-product curve payoffs with penalties in both states?
Exact rational arithmetic only (fractions.Fraction). Independent implementation by Claude;
does not import ChatGPT's verifiers. Also re-derives GT-04 independently.
Run: python3 -I gt/gt05.py  -> gt/gt05_results.json
"""
from fractions import Fraction as F
from itertools import product
import json, time, os

T0 = time.process_time()
PI, Q, QF, U = F(1, 20), F(4, 5), F(4, 5), F(1, 2)
R = F(79, 80)                      # fee retention per side
X0, ZG, ZB = F(45), F(90), F(30)   # entry virtual SOL; terminal external virtual SOL
K = F(30) * 1073000000             # classic curve invariant (virtual SOL x virtual tokens)
GRAD_R1 = K / 279900000            # virtual SOL at curve completion (793.1M tokens sold) = 115.005...
STAKE = F(1, 2)
TS = [F(j, 100) for j in range(101)]
XS = [F(0), F(5), F(10), F(15), F(20)]
CELLS = [('l', 0), ('l', 1), ('h', 0), ('h', 1)]   # (own signal, fast entered)


def fast_probs(t, u=U, qf=QF):
    g = t * qf + (1 - t) * u          # P(fast enters | G)
    h = t * (1 - qf) + (1 - t) * u    # P(fast enters | B)
    return g, h


def cell_values(t, ret):
    """ret[(state, f)] = slow trader's return per unit stake. Returns J[(s, f)]."""
    g, h = fast_probs(t)
    J = {}
    for s, f in CELLS:
        ps_g = Q if s == 'h' else 1 - Q
        ps_b = 1 - Q if s == 'h' else Q
        pf_g = g if f else 1 - g
        pf_b = h if f else 1 - h
        J[(s, f)] = PI * ps_g * pf_g * ret[('G', f)] + (1 - PI) * ps_b * pf_b * ret[('B', f)]
    return J


def policies(J):
    """All 16 deterministic action-observed policies (bit order = CELLS)."""
    out = {}
    for bits in product((0, 1), repeat=4):
        out[''.join(map(str, bits))] = sum(J[c] for c, b in zip(CELLS, bits) if b)
    return out


def summarise(J):
    pol = policies(J)
    v_obs = max(pol.values())
    best = [k for k, v in pol.items() if v == v_obs]
    # blind: action may depend on own signal only (policies with equal bits within each signal)
    blind = {k: v for k, v in pol.items() if k[0] == k[1] and k[2] == k[3]}
    v_blind = max(blind.values())
    # closed-form cross-check of the positive-part identity
    assert v_obs == sum(max(F(0), v) for v in J.values())
    assert v_blind == sum(max(F(0), J[(s, 0)] + J[(s, 1)]) for s in 'lh')
    return v_obs, v_blind, min(best), pol


# ---------- payoffs ----------

def ret_infinitesimal(z, w):
    return R * R * (z / w) ** 2 - 1


def ret_finite(z, w, s=STAKE):
    d = R * s
    Qtok = K * d / (w * (w + d))
    Rt = z + d                                   # own net contribution folded into terminal reserve
    gross = Rt - K / (K / Rt + Qtok)
    L = R * Rt * Rt * Qtok / (K + Rt * Qtok)
    assert L == R * gross                        # two independent expressions agree exactly
    # feasibility
    assert w + d <= GRAD_R1 and Rt <= GRAD_R1, 'graduation'
    assert gross <= Rt - 30, 'real-SOL floor'
    assert Qtok <= K / 30 - K / Rt, 'token inventory'
    return L / s - 1


def payoff_table(kind, X):
    f = ret_infinitesimal if kind == 'infinitesimal' else ret_finite
    return {('G', 0): f(ZG, X0), ('B', 0): f(ZB, X0), ('G', 1): f(ZG, X0 + X), ('B', 1): f(ZB, X0 + X)}


# ---------- analytic theorem (u = 1/2, qF = 4/5) ----------

def rho(ret, f):
    A, B = ret[('G', f)], -ret[('B', f)]
    return PI * Q * A / ((1 - PI) * (1 - Q) * B)


def X_at_rho(Kv, kind='infinitesimal'):
    """Infinitesimal stake: rho1(X) = Kv is linear in v = 1/w^2 -> closed form."""
    c = PI * Q / ((1 - PI) * (1 - Q))
    v = (Kv + c) / (R * R * (c * ZG ** 2 + Kv * ZB ** 2))
    return 1 / v   # w^2 ; X = sqrt(w^2) - 45 (irrational; float reported)


def run_variant(kind):
    rows, reversal, strict_obs = [], {}, {}
    for X in XS:
        ret = payoff_table(kind, X)
        r0, r1 = rho(ret, 0), rho(ret, 1)
        seq = []
        for t in TS:
            J = cell_values(t, ret)
            vo, vb, pol, allp = summarise(J)
            # low-signal cells
            assert J[('l', 0)] <= 0 and J[('l', 1)] <= 0
            seq.append((t, vo, vb, pol))
            if t in (0, F(1, 4), F(1, 2), F(3, 4), 1):
                rows.append(dict(X=float(X), t=float(t), V_obs=float(vo), V_blind=float(vb), obs_value=float(vo - vb), policy=pol,
                                 all16={k: float(v) for k, v in allp.items()}))
        pos = [vo > 0 for _, vo, _, _ in seq]
        # reversal: positive -> zero for some t -> positive again, as t increases
        first_zero = next((i for i, p in enumerate(pos) if not p), None)
        rev = first_zero is not None and any(pos[first_zero:]) and any(pos[:first_zero])
        reversal[float(X)] = dict(reversal=rev, positive_t=[float(seq[i][0]) for i, p in enumerate(pos) if p][:3] + ['...'] +
                                  [float(seq[i][0]) for i, p in enumerate(pos) if p][-3:],
                                  n_positive=sum(pos), rho0=float(r0), rho1=float(r1),
                                  theorem_predicts=bool(r0 > 1 and r1 > F(1, 4) and r0 * r1 < 1))
        assert reversal[float(X)]['theorem_predicts'] == rev, (kind, X)
        strict_obs[float(X)] = sum(vo > vb for _, vo, vb, _ in seq)
    return rows, reversal, strict_obs


def fast_checks(kind):
    ret = payoff_table(kind, F(0))     # fast enters at x
    post_h = PI * Q / (PI * Q + (1 - PI) * (1 - Q))
    post_l = PI * (1 - Q) / (PI * (1 - Q) + (1 - PI) * Q)
    ev = lambda p: p * ret[('G', 0)] + (1 - p) * ret[('B', 0)]
    return dict(informed_enter_on_high_EV=float(ev(post_h)), informed_enter_on_low_EV=float(ev(post_l)),
                informative_IR=bool(ev(post_h) > 0 >= ev(post_l)), random_type_EV=float(ev(PI)),
                random_type_is_best_response=bool(ev(PI) >= 0))


def gt04_independent():
    """Re-derive GT-04 (additive penalty in G only) with this module's machinery."""
    out = {}
    a, b = F(5), F(4, 5)
    for delta, u in ((F(3), F(1, 2)),):
        tab = []
        for t in (F(0), F(1, 4), F(1, 3), F(1, 2), F(3, 4), F(1)):
            g = t * QF + (1 - t) * u; h = t * (1 - QF) + (1 - t) * u
            J = {}
            for s, f in CELLS:
                ps_g = Q if s == 'h' else 1 - Q; ps_b = 1 - Q if s == 'h' else Q
                pf_g = g if f else 1 - g; pf_b = h if f else 1 - h
                J[(s, f)] = PI * ps_g * pf_g * (a - delta * f) - (1 - PI) * ps_b * pf_b * b
            vo, vb, pol, _ = summarise(J)
            UF = t * (PI * QF * a - (1 - PI) * (1 - QF) * b) + (1 - t) * u * (PI * a - (1 - PI) * b)
            tab.append(dict(t=str(t), V_obs=str(vo), V_blind=str(vb), UF=str(UF), policy=pol))
        out[f'delta={delta},u={u}'] = tab
        # no-trade interval endpoints
        Hout0 = lambda t: PI * Q * (1 - (t * QF + (1 - t) * u)) * a - (1 - PI) * (1 - Q) * (1 - (t * (1 - QF) + (1 - t) * u)) * b
        out['H_out_root'] = str(F(5, 22)); assert Hout0(F(5, 22)) == 0
        Hin = lambda t: PI * Q * (t * QF + (1 - t) * u) * (a - delta) - (1 - PI) * (1 - Q) * (t * (1 - QF) + (1 - t) * u) * b
        out['H_in_root'] = str(F(15, 29)); assert Hin(F(15, 29)) == 0
    return out


if __name__ == '__main__':
    res = {'spec': 'docs/GT-05-spec.md @ 2ddfd5e', 'gt04_independent': gt04_independent()}
    # fee-only round trip: entry and terminal reserve equal -> r^2 exactly
    assert ret_infinitesimal(X0, X0) == R * R - 1
    res['fee_only_round_trip_finite'] = float(ret_finite(X0, X0))   # finite stake: own contribution also returns
    assert ret_finite(X0, X0) == R * R - 1
    for kind in ('infinitesimal', 'finite'):
        rows, rev, so = run_variant(kind)
        res[kind] = dict(fast=fast_checks(kind), reversal_by_X=rev, strict_observation_value_count_of_101=so, sample_rows=rows,
                         payoffs={str(float(X)): {f'{k[0]}{k[1]}': float(v) for k, v in payoff_table(kind, X).items()} for X in XS})
    # exact X boundaries of the reversal region (infinitesimal)
    ret0 = payoff_table('infinitesimal', F(0)); r0 = rho(ret0, 0)
    w2_hi = X_at_rho(F(1, 4)); w2_lo = X_at_rho(1 / r0)
    res['reversal_X_interval_infinitesimal'] = dict(lower=float(w2_lo) ** .5 - 45, upper=float(w2_hi) ** .5 - 45,
                                                    w2_lower=str(w2_lo), w2_upper=str(w2_hi), rho0=str(r0))
    res['cpu_seconds'] = time.process_time() - T0
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt05_results.json')
    json.dump(res, open(p, 'w'), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ('infinitesimal', 'finite')}, indent=1))
    for kind in ('infinitesimal', 'finite'):
        print(kind, json.dumps(res[kind]['fast']), json.dumps(res[kind]['reversal_by_X'], indent=0), res[kind]['strict_observation_value_count_of_101'])


# ---------- follow-on: general reversal theorem check and minimum own-signal quality ----------

def general_theorem_check(n=2000, seed=7):
    """Reversal iff 0 < t_out < t_in <= 1, with
    t_out = (rho0-1)(1-u) / [(qF-u) rho0 + (qF+u-1)],  t_in = (1-rho1) u / [(qF-u) rho1 + (qF+u-1)],
    valid when qF > u and qF + u > 1. Checked against direct sign enumeration on a fine t-grid."""
    import random
    rnd = random.Random(seed); bad = 0; tested = 0
    for _ in range(n):
        u = F(rnd.randint(30, 70), 100); qf = F(rnd.randint(int(max(u, 1 - u) * 100) + 1, 99), 100)
        r0 = F(rnd.randint(50, 300), 100); r1 = F(rnd.randint(5, 150), 100)
        den0 = (qf - u) * r0 + (qf + u - 1); den1 = (qf - u) * r1 + (qf + u - 1)
        t_out = (r0 - 1) * (1 - u) / den0; t_in = (1 - r1) * u / den1
        pred = 0 < t_out < t_in <= 1
        # direct: scaled cell values with common factor (1-pi)(1-q)B removed
        Hout = lambda t: r0 * (1 - (t * qf + (1 - t) * u)) - (1 - (t * (1 - qf) + (1 - t) * u))
        Hin = lambda t: r1 * (t * qf + (1 - t) * u) - (t * (1 - qf) + (1 - t) * u)
        grid = [F(j, 400) for j in range(401)]
        pos = [Hout(t) > 0 or Hin(t) > 0 for t in grid]
        fz = next((i for i, p in enumerate(pos) if not p), None)
        direct = fz is not None and any(pos[:fz]) and any(pos[fz:])
        # grid can miss intervals narrower than 1/400: skip near-boundary cases
        if pred != direct and min(abs(t_in - t_out), abs(t_in - 1), abs(t_out)) > F(1, 200):
            bad += 1
        tested += 1
    return dict(tested=tested, disagreements=bad)


def min_own_quality(kind):
    """Smallest own-signal precision q giving a strictly positive cell for some t in [0,1].
    Cells are linear in t, so the extremes are t=0 (F-out, likelihood ratio 1) and t=1 (F-in, ratio qF/(1-qF))."""
    out = {}
    for X in XS:
        ret = payoff_table(kind, X)
        A0, B0, A1, B1 = ret[('G', 0)], -ret[('B', 0)], ret[('G', 1)], -ret[('B', 1)]
        q_out = (1 - PI) * B0 / (PI * A0 + (1 - PI) * B0)
        ratio = (1 - PI) * (1 - QF) * B1 / (PI * QF * A1) if A1 > 0 else None
        q_in = ratio / (1 + ratio) if ratio is not None else None
        out[float(X)] = dict(q_star_Fout_t0=float(q_out), q_star_Fin_t1=None if q_in is None else float(q_in),
                             q_star=float(min(q_out, q_in) if q_in is not None else q_out))
    return out


if __name__ == '__main__':
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt05_results.json')
    res = json.load(open(p))
    t1 = time.process_time()
    res['general_theorem_check'] = general_theorem_check()
    res['min_own_quality'] = {k: min_own_quality(k) for k in ('infinitesimal', 'finite')}
    res['cpu_seconds_followon'] = time.process_time() - t1
    json.dump(res, open(p, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('general_theorem_check', 'min_own_quality', 'cpu_seconds', 'cpu_seconds_followon')}, indent=1))
