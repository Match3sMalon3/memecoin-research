"""GT-05 referee corrections (Issue #2, item 1). Exact arithmetic. Original gt05.py/results untouched.
Run: python3 -I gt/gt05_corrections.py -> gt/gt05_corrections.json"""
from fractions import Fraction as F
import json, os, sys, time
import sympy as sp
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gt05 as g

t0 = time.process_time()
out = {}

# (1) Symbolic proof of the monotonicity used by the theorem.
# Scaled cells (common positive factor (1-pi)(1-q)B_f removed; B_f > 0):
#   Hout(t) = rho0*(1-g(t)) - (1-h(t)),  Hin(t) = rho1*g(t) - h(t)
#   g = u + (qF-u) t,  h = u + (1-qF-u) t
t, u, qF, r0, r1 = sp.symbols('t u q_F rho0 rho1', real=True)
gg = u + (qF - u) * t; hh = u + (1 - qF - u) * t
Hout = r0 * (1 - gg) - (1 - hh); Hin = r1 * gg - hh
d_out = sp.expand(sp.diff(Hout, t)); d_in = sp.expand(sp.diff(Hin, t))
out['slope_Hout'] = str(d_out)            # = -[(qF-u) rho0 + (qF+u-1)]
out['slope_Hin'] = str(d_in)              # = +[(qF-u) rho1 + (qF+u-1)]
assert sp.simplify(d_out + ((qF - u) * r0 + (qF + u - 1))) == 0
assert sp.simplify(d_in - ((qF - u) * r1 + (qF + u - 1))) == 0
tout = sp.solve(sp.Eq(Hout, 0), t)[0]; tin = sp.solve(sp.Eq(Hin, 0), t)[0]
assert sp.simplify(tout - (r0 - 1) * (1 - u) / ((qF - u) * r0 + (qF + u - 1))) == 0
assert sp.simplify(tin - (1 - r1) * u / ((qF - u) * r1 + (qF + u - 1))) == 0
out['roots_verified_symbolically'] = True

# (2) Registered cases: distance from the degenerate boundaries t_out = t_in and t_in = 1.
def roots(r0v, r1v, uu=g.U, qf=g.QF):
    den0 = (qf - uu) * r0v + (qf + uu - 1); den1 = (qf - uu) * r1v + (qf + uu - 1)
    return (r0v - 1) * (1 - uu) / den0, (1 - r1v) * uu / den1
deg = {}
for kind in ('infinitesimal', 'finite'):
    for X in g.XS:
        ret = g.payoff_table(kind, X)
        a, b = roots(g.rho(ret, 0), g.rho(ret, 1))
        deg[f'{kind}_X{int(X)}'] = dict(t_out=float(a), t_in=float(b), t_out_eq_t_in=a == b, t_in_eq_1=b == 1,
                                       strict_reversal=bool(0 < a < b < 1))
out['registered_cases'] = deg

# (3) Per-entry (conditional) versus per-opportunity fast EV.
pe = {}
for kind in ('infinitesimal', 'finite'):
    ret = g.payoff_table(kind, F(0))
    PH = g.PI * g.Q + (1 - g.PI) * (1 - g.Q)                       # P(high signal)
    post_h = g.PI * g.Q / PH
    ev_h = post_h * ret[('G', 0)] + (1 - post_h) * ret[('B', 0)]
    ev_rand = g.PI * ret[('G', 0)] + (1 - g.PI) * ret[('B', 0)]
    pe[kind] = dict(informed_per_entry=float(ev_h), P_high=float(PH), informed_per_opportunity=float(PH * ev_h),
                    random_per_entry=float(ev_rand), random_per_opportunity=float(g.U * ev_rand))
out['fast_EV'] = pe

# (4) The ~79% threshold as an explicit function (not a universal constant).
q = sp.symbols('q'); pi, A0, B0 = sp.symbols('pi A0 B0', positive=True)
qstar = sp.solve(sp.Eq(pi * q * A0, (1 - pi) * (1 - q) * B0), q)[0]
out['q_star_formula'] = str(sp.simplify(qstar))
ret = g.payoff_table('infinitesimal', F(0))
out['q_star_registered'] = float(qstar.subs({pi: sp.Rational(1, 20), A0: sp.Rational(ret[('G', 0)].numerator, ret[('G', 0)].denominator),
                                              B0: -sp.Rational(ret[('B', 0)].numerator, ret[('B', 0)].denominator)}))
# sensitivity: same payoffs, other priors
out['q_star_by_prior'] = {str(p): float((1 - p) * (-ret[('B', 0)]) / (p * ret[('G', 0)] + (1 - p) * (-ret[('B', 0)])))
                          for p in (F(1, 100), F(1, 20), F(1, 10), F(1, 4))}

# (5) Subthreshold t=1 case is a combined posterior, not pure copying: posterior in cell (own h, fast in) at X=0, q=0.481 vs fast-only posterior.
qq = F(481, 1000); ret0 = g.payoff_table('infinitesimal', F(0))
post_fast_only = g.PI * g.QF / (g.PI * g.QF + (1 - g.PI) * (1 - g.QF))
post_both = g.PI * qq * g.QF / (g.PI * qq * g.QF + (1 - g.PI) * (1 - qq) * (1 - g.QF))
out['t1_X0_posteriors'] = dict(fast_action_only=float(post_fast_only), own_h_plus_fast_in=float(post_both),
                               EV_fast_only=float(post_fast_only * ret0[('G', 1)] + (1 - post_fast_only) * ret0[('B', 1)]),
                               EV_combined=float(post_both * ret0[('G', 1)] + (1 - post_both) * ret0[('B', 1)]))
out['cpu_seconds'] = time.process_time() - t0
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt05_corrections.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
