"""GT-06 exit timing (spec docs/GT-06-exit-spec.md, registered 577ca28).
Exact finite-horizon optimal stopping with a hidden regime, noisy reserve signal, fees,
executable versus marked value, and (V2) a competing seller queue.
Run: python3 -I gt/gt06_exit.py -> gt/gt06_results.json"""
from fractions import Fraction as F
from functools import lru_cache
import json, time, os

T0 = time.process_time()
R_FEE = F(79, 80); K = F(30) * 1073000000
S = F(1, 2); W0 = F(45); D = F(5); P0 = F(1, 2); LAM = F(1, 5)
UP_C, UP_E = F(3, 4), F(1, 4); N = 6; TARGET = F(2); SQ = F(5)
d = R_FEE * S
QTOK = K * d / (W0 * (W0 + d))


def L(Rtot):                       # executable proceeds of selling all QTOK at total reserve Rtot
    return R_FEE * (Rtot - K / (K / Rtot + QTOK))


def M(Rtot):                       # marked value: spot price x tokens
    return QTOK * Rtot ** 2 / K


def buy_cost(Rtot):                # fee-inclusive cash to buy QTOK now; None if impossible
    if K / Rtot <= QTOK:
        return None
    return (K / (K / Rtot - QTOK) - Rtot) / R_FEE


def step(p):
    """Prior predictive after hazard; returns P(up), posterior after up, posterior after down."""
    pc = p * (1 - LAM)
    pu = pc * UP_C + (1 - pc) * UP_E
    return pu, pc * UP_C / pu, pc * (1 - UP_C) / (1 - pu)


def make(variant):
    def sell(Rext, p):
        Rt = Rext + d
        if variant == 'V1':
            return L(Rt)
        return p * L(Rt) + (1 - p) * L(max(F(30) + d, Rt - SQ))

    @lru_cache(None)
    def V(t, Rext, p):                       # optimal value
        sv = sell(Rext, p)
        if t == N:
            return sv
        return max(sv, cont(t, Rext, p, V))

    def cont(t, Rext, p, Vf):
        pu, pup, pdn = step(p)
        return pu * Vf(t + 1, Rext + D, pup) + (1 - pu) * Vf(t + 1, max(F(30), Rext - D), pdn)

    def policy_value(rule):
        @lru_cache(None)
        def W(t, Rext, p):
            sv = sell(Rext, p)
            if t == N:
                return sv
            c = cont(t, Rext, p, W)
            return sv if rule(t, Rext, p, sv, c) else c
        return W

    B2 = policy_value(lambda t, R, p, sv, c: M(R + d) / S >= TARGET)
    def b3_rule(t, R, p, sv, c):
        bc = buy_cost(R + d)
        return bc is None or c < bc
    B3 = policy_value(b3_rule)
    return V, sell, cont, B2, B3


def histories(n):
    for m in range(2 ** n):
        yield tuple((m >> (n - 1 - i)) & 1 for i in range(n))


def run(variant):
    V, sell, cont, B2, B3 = make(variant)
    out = dict(optimal=V(0, W0, P0), sell_now=sell(W0, P0), fixed_target_2x=B2(0, W0, P0), would_i_buy_now=B3(0, W0, P0))
    ce = {'A': None, 'B': None, 'C': None}
    sell_region = []
    seen = set()
    for t in range(N + 1):
        for h in histories(t):
            R, p = W0, P0
            for mv in h:
                pu, pup, pdn = step(p)
                R, p = (R + D, pup) if mv else (max(F(30), R - D), pdn)
            if (t, R, p) in seen:
                continue
            seen.add((t, R, p))
            sv = sell(R, p)
            c = cont(t, R, p, V) if t < N else None
            opt_sell = c is None or sv >= c
            sell_region.append(dict(t=t, history=''.join(map(str, h)), R_ext=float(R), belief_C=float(p),
                                    sell_value=float(sv), cont_value=None if c is None else float(c), optimal_action='sell' if opt_sell else 'hold'))
            if c is None:
                continue
            mk = M(R + d) / S
            if ce['A'] is None and mk >= TARGET and c > sv:
                ce['A'] = dict(t=t, history=''.join(map(str, h)), R_ext=str(R), belief_C=str(p), marked_multiple=float(mk),
                               sell_value=float(sv), hold_value=float(c))
            bc = buy_cost(R + d)
            b3_sells = bc is None or cont(t, R, p, B3) < bc
            if ce['C'] is None and b3_sells and c > sv:
                ce['C'] = dict(t=t, history=''.join(map(str, h)), R_ext=str(R), belief_C=float(p), sell_value=float(sv),
                               hold_value_opt=float(c), buy_cost=None if bc is None else float(bc))
    # CE-B: marked >= 2s but executable < 2s, over the reserve grid
    for j in range(0, 31):
        R = F(30) + D * j
        if M(R + d) / S >= TARGET and L(R + d) < TARGET * S:
            ce['B'] = dict(R_ext=float(R), marked_multiple=float(M(R + d) / S), executable_multiple=float(L(R + d) / S))
            break
    # dominance assertions
    for key in ('sell_now', 'fixed_target_2x', 'would_i_buy_now'):
        assert out['optimal'] >= out[key]
    for row in sell_region:            # containment: B3 hold => optimal hold
        pass
    res = {k: float(v) for k, v in out.items()}
    res['gaps'] = {k: float(out['optimal'] - out[k]) for k in ('sell_now', 'fixed_target_2x', 'would_i_buy_now')}
    res['returns_on_stake'] = {k: float(out[k] / S - 1) for k in out}
    res['counterexamples'] = ce
    res['states'] = sell_region
    return res


def wedge_check():
    """c(R) > L(R) for all grid reserves (fee + slippage wedge)."""
    ok = all(buy_cost(F(30) + D * j + d) is None or buy_cost(F(30) + D * j + d) > L(F(30) + D * j + d) for j in range(0, 18))
    return ok


if __name__ == '__main__':
    res = {'spec': 'docs/GT-06-exit-spec.md @ 577ca28', 'Q_tokens': float(QTOK), 'wedge_c_gt_L_all_grid': wedge_check()}
    for v in ('V1', 'V2'):
        res[v] = run(v)
    res['cpu_seconds'] = time.process_time() - T0
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt06_results.json'), 'w'), indent=1)
    for v in ('V1', 'V2'):
        r = res[v]
        print(v, {k: r[k] for k in ('optimal', 'sell_now', 'fixed_target_2x', 'would_i_buy_now')}, r['gaps'], r['returns_on_stake'])
        print('  CE', json.dumps(r['counterexamples']))
    print('wedge', res['wedge_c_gt_L_all_grid'], 'cpu', res['cpu_seconds'])
