"""Cross-checks for GT-07B using a different computation path (sympy, state-conditional action probabilities)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sympy as sp
from fractions import Fraction as F

R = sp.Rational
Pf = lambda x: R(79, 80) * x * x / (600 + x)
yf = lambda x: R(600) * x / (600 + x)

def payoff_sym(p0, q0, q1, st0, st1, prio):
    """Ex-ante payoff via P(wait | state) for each player (independent given state)."""
    tot = [0, 0]
    for th, pt, d in (('C', p0, 15), ('E', 1 - p0, -10)):
        ph = lambda q: q if th == 'C' else 1 - q          # P(h | state)
        w0 = (1 - ph(q0)) * int(st0[0] == 'W') + ph(q0) * int(st0[1] == 'W')
        w1 = (1 - ph(q1)) * int(st1[0] == 'W') + ph(q1) * int(st1[1] == 'W')
        s1, s2 = Pf(R(60)), Pf(yf(R(60))); ws = Pf(yf(R(60)) + d); a, b = Pf(R(60) + d), Pf(yf(R(60) + d))
        if prio == 'fair':
            ss = ((s1 + s2) / 2,) * 2; ww = ((a + b) / 2,) * 2
        else:
            ss = (s1, s2); ww = (a, b)
        cells = {(0, 0): ss, (0, 1): (s1, ws), (1, 0): (ws, s1), (1, 1): ww}
        for (a0, a1), v in cells.items():
            pr = (w0 if a0 else 1 - w0) * (w1 if a1 else 1 - w1)
            tot[0] += pt * pr * v[0]; tot[1] += pt * pr * v[1]
    return tot

d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt07b_results.json')))
n = 0
for g in d['games']:
    for e, pay in zip(g['pure_NE'], g['pure_payoffs']):
        v = payoff_sym(R(g['p0']), R(g['q0']), R(g['q1']), e[0], e[1], g['prio'])
        assert abs(float(v[0]) - pay[0]) < 1e-12 and abs(float(v[1]) - pay[1]) < 1e-12
        n += 1
    for m in g['mixed_NE']:
        # indifference check via independent path: mixing over pure strategies
        s0 = {k: R(v) for k, v in m['sigma0'].items()}; s1 = {k: R(v) for k, v in m['sigma1'].items()}
        v0 = sum(s0[a] * s1[b] * payoff_sym(R(g['p0']), R(g['q0']), R(g['q1']), a, b, g['prio'])[0] for a in s0 for b in s1)
        for a in ('SS', 'SW', 'WS', 'WW'):
            dev = sum(s1[b] * payoff_sym(R(g['p0']), R(g['q0']), R(g['q1']), a, b, g['prio'])[0] for b in s1)
            assert dev <= v0
        assert abs(float(v0) - m['payoff'][0]) < 1e-12
        n += 1
print('cross-checked equilibria:', n, 'OK')
