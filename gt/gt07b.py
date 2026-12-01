"""GT-07B (spec docs/GT-07B-spec.md, registered 93917a2): Bayesian exit preemption with private signals.
Stylised abstract game; exact Fractions. Run: python3 -I gt/gt07b.py -> gt/gt07b_results.json"""
from fractions import Fraction as F
from itertools import product, combinations
import json, os, time

T0 = time.process_time()
r = F(79, 80); R0 = F(60)
P = lambda x: r * x * x / (600 + x)
y = lambda x: 600 * x / (600 + x)
D = {'C': F(15), 'E': F(-10)}
STRATS = ['SS', 'SW', 'WS', 'WW']          # action on (l, h); S = sell now (0), W = wait (1)
ACT = {s: {'l': int(s[0] == 'W'), 'h': int(s[1] == 'W')} for s in STRATS}
P0S = [F(2, 5), F(9, 20), F(1, 2)]
QS = [F(1, 2), F(3, 5), F(7, 10), F(4, 5), F(9, 10)]
UNI = F(138, 385)                          # lone-holder waiting threshold (GT-07A, verified)


def u_state(theta, a0, a1, prio):
    d = D[theta]; s1, s2 = P(R0), P(y(R0))
    if (a0, a1) == (0, 0):
        return ((s1 + s2) / 2,) * 2 if prio == 'fair' else (s1, s2)
    if (a0, a1) == (0, 1):
        return (s1, P(y(R0) + d))
    if (a0, a1) == (1, 0):
        return (P(y(R0) + d), s1)
    w1, w2 = P(R0 + d), P(y(R0 + d))
    return ((w1 + w2) / 2,) * 2 if prio == 'fair' else (w1, w2)


def game(p0, q0, q1, prio):
    U = {}
    for s0, s1 in product(STRATS, STRATS):
        tot = [F(0), F(0)]
        for theta, pt in (('C', p0), ('E', 1 - p0)):
            for g0, g1 in product('lh', 'lh'):
                pr0 = q0 if (g0 == 'h') == (theta == 'C') else 1 - q0
                pr1 = q1 if (g1 == 'h') == (theta == 'C') else 1 - q1
                v = u_state(theta, ACT[s0][g0], ACT[s1][g1], prio)
                w = pt * pr0 * pr1
                tot[0] += w * v[0]; tot[1] += w * v[1]
        U[(s0, s1)] = tuple(tot)
    return U


def pure_ne(U):
    return [(a, b) for a, b in U if all(U[(a, b)][0] >= U[(x, b)][0] for x in STRATS) and all(U[(a, b)][1] >= U[(a, x)][1] for x in STRATS)]


def solve(A, b):
    """Exact Gaussian elimination; returns unique solution or None."""
    n = len(A); M = [row[:] + [bb] for row, bb in zip(A, b)]
    for c in range(n):
        piv = next((i for i in range(c, n) if M[i][c] != 0), None)
        if piv is None:
            return None
        M[c], M[piv] = M[piv], M[c]
        for i in range(n):
            if i != c and M[i][c] != 0:
                f = M[i][c] / M[c][c]
                M[i] = [x - f * z for x, z in zip(M[i], M[c])]
    return [M[i][n] / M[i][i] for i in range(n)]


def mixed_ne(U, A0=STRATS, A1=STRATS):
    """Support enumeration, equal-size supports >= 2, over strategy sets A0, A1.
    For an uninformative player (q = 1/2), SW and WS are payoff-equivalent to the 50/50 mix of SS and WW,
    so the reduced set {SS, WW} is used (mixtures over it span all behaviour)."""
    out = []
    for k in range(2, min(len(A0), len(A1)) + 1):
        for S0 in combinations(A0, k):
            for S1 in combinations(A1, k):
                # sigma1 on S1 makes player 0 indifferent over S0: unknowns sigma1 (k) and value v0
                A = [[U[(a, b)][0] for b in S1] + [F(-1)] for a in S0] + [[F(1)] * k + [F(0)]]
                x1 = solve(A, [F(0)] * k + [F(1)])
                A = [[U[(a, b)][1] for a in S0] + [F(-1)] for b in S1] + [[F(1)] * k + [F(0)]]
                x0 = solve(A, [F(0)] * k + [F(1)])
                if x0 is None or x1 is None:
                    continue
                sig0, v1 = x0[:k], x0[k]; sig1, v0 = x1[:k], x1[k]
                if min(sig0) <= 0 or min(sig1) <= 0:
                    continue
                m0 = dict(zip(S0, sig0)); m1 = dict(zip(S1, sig1))
                pay0 = lambda a: sum(m1[b] * U[(a, b)][0] for b in S1)
                pay1 = lambda b: sum(m0[a] * U[(a, b)][1] for a in S0)
                if any(pay0(a) > v0 for a in STRATS) or any(pay1(b) > v1 for b in STRATS):
                    continue
                out.append(dict(sigma0={a: str(v) for a, v in m0.items()}, sigma1={b: str(v) for b, v in m1.items()},
                                payoff=(v0, v1)))
    return out


def unilateral(p0, q):
    """Lone holder with signal q: value of optimal sell/wait per signal."""
    val = F(0); policy = {}
    for g in 'lh':
        pc = p0 * (q if g == 'h' else 1 - q); pe = (1 - p0) * (1 - q if g == 'h' else q)
        post = pc / (pc + pe)
        wait = post * P(R0 + D['C']) + (1 - post) * P(R0 + D['E'])
        policy[g] = 'W' if post > UNI else 'S'
        assert (wait > P(R0)) == (post > UNI)
        val += (pc + pe) * max(P(R0), wait)
    return val, policy['l'] + policy['h']


res = {'games': []}
for prio, p0, q0, q1 in product(('fair', 'priority'), P0S, QS, QS):
    U = game(p0, q0, q1, prio)
    degenerate = q0 == F(1, 2) or q1 == F(1, 2)
    pne = pure_ne(U)
    A0 = ['SS', 'WW'] if q0 == F(1, 2) else STRATS
    A1 = ['SS', 'WW'] if q1 == F(1, 2) else STRATS
    if q0 == F(1, 2):   # check the payoff-equivalence used for the reduction
        assert all(U[('SW', b)] == U[('WS', b)] == tuple((x + z) / 2 for x, z in zip(U[('SS', b)], U[('WW', b)])) for b in STRATS)
    if q1 == F(1, 2):
        assert all(U[(a, 'SW')] == U[(a, 'WS')] == tuple((x + z) / 2 for x, z in zip(U[(a, 'SS')], U[(a, 'WW')])) for a in STRATS)
    mne = mixed_ne(U, A0, A1)
    pays = [U[e] for e in pne] + [m['payoff'] for m in mne]
    res['games'].append(dict(prio=prio, p0=str(p0), q0=str(q0), q1=str(q1), degenerate=degenerate,
                             pure_NE=[list(e) for e in pne], pure_payoffs=[[float(x) for x in U[e]] for e in pne],
                             mixed_NE=[dict(sigma0=m['sigma0'], sigma1=m['sigma1'], payoff=[float(x) for x in m['payoff']]) for m in mne],
                             p0_payoff_range=[float(min(p[0] for p in pays)), float(max(p[0] for p in pays))] if pays else None,
                             p1_payoff_range=[float(min(p[1] for p in pays)), float(max(p[1] for p in pays))] if pays else None,
                             n_equilibria=len(pays)))
    if not pays:
        res.setdefault('no_equilibrium_found', []).append([prio, str(p0), str(q0), str(q1)])

# benchmarks
res['common_belief'] = {}
for prio, p0 in product(('fair', 'priority'), P0S):
    U = game(p0, F(1, 2), F(1, 2), prio)       # uninformative signals = common belief
    res['common_belief'][f'{prio}@{p0}'] = {'pure_NE_SSxSS_or_WWxWW': [list(e) for e in pure_ne(U) if e[0] in ('SS', 'WW') and e[1] in ('SS', 'WW')]}
res['unilateral'] = {f'p0={p0},q={q}': dict(value=float(unilateral(p0, q)[0]), policy=unilateral(p0, q)[1]) for p0 in P0S for q in QS}
res['cpu_seconds'] = time.process_time() - T0
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt07b_results.json'), 'w'), indent=1)
print('games', len(res['games']), 'cpu', res['cpu_seconds'])
