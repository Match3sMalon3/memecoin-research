"""Independent derivation of GT-07A (spec docs/GT-07A-spec.md). Does not import gt/gt07a.py.
Closed form: selling a position with RQ/k = x/600 at virtual reserve x yields
  P(x) = r * x^2 / (600 + x)   and leaves reserve  y(x) = 600 x / (600 + x).
Actions: 0 = sell now, 1 = wait (forced sale next period). Flow d = +15 (prob p) or -10.
Compares against ChatGPT's earlier printed output (gt/evidence/gt07a_chatgpt_output_20261201.txt).
Run: python3 -I gt/gt07a_check.py -> gt/gt07a_check.json"""
from fractions import Fraction as F
import json, os, time, itertools
import sympy as sp

t0 = time.process_time()
r = F(79, 80); R0 = F(60); K = F(30) * 1073000000; GRAD = K / 279900000
Q = K / 600


def P(x):
    return r * x * x / (600 + x)


def y(x):
    return 600 * x / (600 + x)


def feasible(x):
    """Reserve before sale x, after sale y(x): must stay in [30, graduation]; tokens sold <= outstanding."""
    return 30 <= y(x) < x <= GRAD and Q <= K / 30 - K / x


# all reserves at which a sale can occur
for x in (R0, y(R0), y(R0) + 15, y(R0) - 10, R0 + 15, R0 - 10, y(R0 + 15), y(R0 - 10)):
    assert feasible(x), x
# the second sale after both sell still leaves the other's tokens outstanding: check inventory jointly
assert 2 * Q <= K / 30 - K / R0


def E(p, f):
    return p * f(F(15)) + (1 - p) * f(F(-10))


def matrix(p, prio):
    s1, s2 = P(R0), P(y(R0))
    ws = E(p, lambda d: P(y(R0) + d))                  # wait while the other sold now
    w1 = E(p, lambda d: P(R0 + d)); w2 = E(p, lambda d: P(y(R0 + d)))
    if prio == 'fair':
        return {(0, 0): ((s1 + s2) / 2,) * 2, (0, 1): (s1, ws), (1, 0): (ws, s1), (1, 1): ((w1 + w2) / 2,) * 2}
    return {(0, 0): (s1, s2), (0, 1): (s1, ws), (1, 0): (ws, s1), (1, 1): (w1, w2)}


def gain_to_wait(m, i, opp):
    a1 = (1, opp) if i == 0 else (opp, 1); a0 = (0, opp) if i == 0 else (opp, 0)
    return m[a1][i] - m[a0][i]


def pure_ne(m):
    return sorted(a for a in m if all(m[a][i] >= m[(1 - a[0], a[1]) if i == 0 else (a[0], 1 - a[1])][i] for i in (0, 1)))


def mixed(m):
    """Fully mixed NE (wait probabilities sigma0, sigma1) if it exists."""
    sig = []
    for i in (1, 0):        # opponent of player i chooses sigma to make i indifferent
        a, b = gain_to_wait(m, i, 0), gain_to_wait(m, i, 1)
        if a * b >= 0:
            return None
        sig.append(a / (a - b))
    return tuple(sig)       # (sigma0, sigma1)


out = {}
# closed-form entries in p (sympy, exact)
ps = sp.symbols('p')
def Ps(x): return sp.Rational(79, 80) * sp.Rational(x) * x / (600 + x)
def ys(x): return sp.Rational(600) * x / (600 + x)
sym = {
    's1': Ps(60), 's2': Ps(ys(60)),
    'wait_after_other_sold': sp.expand(ps * Ps(ys(60) + 15) + (1 - ps) * Ps(ys(60) - 10)),
    'w_first': sp.expand(ps * Ps(75) + (1 - ps) * Ps(50)),
    'w_second': sp.expand(ps * Ps(ys(75)) + (1 - ps) * Ps(ys(50))),
}
out['closed_form'] = {k: str(sp.nsimplify(v)) for k, v in sym.items()}

for prio in ('fair', 'priority'):
    m0, m1 = matrix(F(0), prio), matrix(F(1), prio)
    roots = {}
    for i, opp in itertools.product((0, 1), repeat=2):
        lo, hi = gain_to_wait(m0, i, opp), gain_to_wait(m1, i, opp)
        roots[f'player{i}_opp_{"wait" if opp else "sell"}'] = -lo / (hi - lo)     # linear in p
    cuts = sorted(set(roots.values()))
    # evaluate equilibria on every open interval between crossings and at each crossing (exact)
    probe = []
    edges = [F(0)] + cuts + [F(1)]
    for a, b in zip(edges, edges[1:]):
        probe.append(('open', a, b, (a + b) / 2))
        probe.append(('point', b, b, b))
    probe.insert(0, ('point', F(0), F(0), F(0)))
    regions = []
    for kind, a, b, pt in probe:
        m = matrix(pt, prio)
        regions.append(dict(kind=kind, lo=str(a), hi=str(b), lo_f=float(a), hi_f=float(b), pure_NE=pure_ne(m),
                            mixed_wait=None if mixed(m) is None else [str(v) for v in mixed(m)]))
    grid = {}
    for j in range(101):
        grid.setdefault(str(pure_ne(matrix(F(j, 100), prio))), []).append(j)
    out[prio] = dict(roots={k: str(v) for k, v in roots.items()}, roots_f={k: float(v) for k, v in roots.items()},
                     regions=regions, grid_j_by_pure_NE={k: [min(v), max(v), len(v)] for k, v in grid.items()})

# unilateral benchmark: lone holder waits iff E[P(60+d)] > P(60)
pu = sp.solve(sp.Eq(sym['w_first'], sym['s1']), ps)[0]
out['unilateral_wait_threshold'] = str(pu)
# fair game: (wait, wait) Pareto-dominates the unique equilibrium (sell, sell) when p exceeds this cut
ww = (sym['w_first'] + sym['w_second']) / 2; ss = (sym['s1'] + sym['s2']) / 2
pc = sp.solve(sp.Eq(ww, ss), ps)[0]
out['fair_pareto_cut'] = str(pc)
out['fair_dilemma_interval'] = [str(pc), out['fair']['roots']['player0_opp_sell']]
# example matrices at ChatGPT's example points
out['examples'] = {f'{prio}@{p}': {str(k): [str(x) for x in v] for k, v in matrix(p, prio).items()}
                   for prio, p in (('fair', F(47, 100)), ('priority', F(1, 2)))}
out['mixed_examples'] = {'fair@47/100': [float(v) for v in mixed(matrix(F(47, 100), 'fair'))],
                         'priority@1/2': [float(v) for v in mixed(matrix(F(1, 2), 'priority'))]}

# comparison with ChatGPT's printed output (no re-execution of gt07a.py)
ev = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'evidence', 'gt07a_chatgpt_output_20261201.txt')
txt = open(ev).read(); cg = json.loads(txt[:txt.rindex('}') + 1])
cmp = {}
for prio in ('fair', 'priority'):
    theirs = {(d['player'], d['opp']): F(d['exact']) for d in cg[prio]['roots']}
    mine = {(0, 0): out[prio]['roots']['player0_opp_sell'], (0, 1): out[prio]['roots']['player0_opp_wait'],
            (1, 0): out[prio]['roots']['player1_opp_sell'], (1, 1): out[prio]['roots']['player1_opp_wait']}
    cmp[prio] = dict(roots_equal=all(F(mine[k]) == theirs[k] for k in theirs),
                     example_matrix_equal=all(abs(float(F(a)) - b) < 1e-12 for k, v in cg[prio]['matrix'].items()
                                              for a, b in zip(out['examples'][f'{prio}@{"47/100" if prio == "fair" else "1/2"}'][k], v)),
                     mixed_equal=all(abs(a - b) < 1e-12 for a, b in zip(out['mixed_examples'][f'{prio}@{"47/100" if prio == "fair" else "1/2"}'], cg[prio]['mixed_wait'])),
                     their_grid=cg[prio]['grid'])
out['comparison_with_chatgpt'] = cmp
out['cpu_seconds'] = time.process_time() - t0
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt07a_check.json'), 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('closed_form', 'unilateral_wait_threshold', 'comparison_with_chatgpt', 'mixed_examples', 'cpu_seconds')}, indent=1))
for prio in ('fair', 'priority'):
    print(prio, out[prio]['roots_f'])
    for rg in out[prio]['regions']:
        print('  ', rg['kind'], round(rg['lo_f'], 5), round(rg['hi_f'], 5), rg['pure_NE'], rg['mixed_wait'] and [round(float(F(x)), 4) for x in rg['mixed_wait']])
