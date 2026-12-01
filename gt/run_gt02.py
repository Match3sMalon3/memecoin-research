"""GT-02 runner: symbolic check, Monte Carlo verification, boundary maps, counterexamples.
Budget: 60 CPU seconds (CRP C07). Writes gt/gt02_results.json."""
import json, time, sys
import numpy as np, sympy as sp
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from gt02 import *

t0 = time.process_time()
R = {'budget_cpu_s': 60}

# --- 1. symbolic: V1 boundary ---
pi, qF, qS, a, b, d = sp.symbols('pi q_F q_S a b delta', positive=True)
UF = pi*qF*a - (1-pi)*(1-qF)*b
US = pi*qS*(a - d*qF) - (1-pi)*(1-qS)*b
sol = sp.solve(sp.Eq(US, UF), d)[0]
target = (qS-qF)*(pi*a + (1-pi)*b)/(pi*qS*qF)
R['v1_symbolic'] = {'delta_star': str(sp.simplify(sol)), 'matches_closed_form': bool(sp.simplify(sol - target) == 0),
                    'dUS_minus_UF_d_delta': str(sp.simplify(sp.diff(US-UF, d)))}

# illustrative parameter sets (NOT calibrated to data)
P = {'trench_like': dict(pi=0.05, a=5.0, b=0.8), 'balanced': dict(pi=0.3, a=1.0, b=0.5)}
R['informative_optimal'] = {k: {str(q): informative_is_optimal(v['pi'], q, v['a'], v['b']) for q in (0.7, 0.8, 0.9, 0.95)} for k, v in P.items()}

# --- 2. Monte Carlo verification of analytic payoffs ---
N = 400_000
checks = []
for name, p in P.items():
    for dd in (0.0, 0.5 * p['a'], 1.2 * p['a']):
        aF, aS = v1(p['pi'], 0.8, 0.9, p['a'], p['b'], dd)
        mF, mS, sF, sS = mc('v1', N, 1, **p, d=dd, qF=0.8, qS=0.9)
        checks.append(('v1', name, dd, aF, mF, sF, aS, mS, sS))
        UF2, US2, pol = v2(p['pi'], 0.8, 0.9, p['a'], p['b'], dd)
        mF, mS, sF, sS = mc('v2', N, 2, **p, d=dd, qF=0.8, qS=0.9, policy=pol)
        checks.append(('v2', name, dd, UF2, mF, sF, US2, mS, sS))
        UF3, US3, pol3 = v3(p['pi'], 0.8, 0.85, p['a'], p['b'], dd, 0.2 * p['b'])
        mF, mS, sF, sS = mc('v3', N, 3, **p, d=dd, eps=0.2 * p['b'], qc=0.8, qp=0.85, policy=pol3)
        checks.append(('v3', name, dd, UF3, mF, sF, US3, mS, sS))
R['mc_checks'] = [dict(variant=c[0], params=c[1], delta=c[2], UF_analytic=c[3], UF_mc=c[4], UF_z=(c[4]-c[3])/c[5] if c[5] else 0,
                       US_analytic=c[6], US_mc=c[7], US_z=(c[7]-c[6])/c[8] if c[8] else 0) for c in checks]
R['mc_max_abs_z'] = max(max(abs(x['UF_z']), abs(x['US_z'])) for x in R['mc_checks'])

# --- 3. boundaries ---
B = {}
for name, p in P.items():
    rows = []
    for qs in (0.85, 0.9, 0.95, 0.99):
        ds = v1_boundary(p['pi'], 0.8, qs, p['a'], p['b'])
        # V2 / V3 boundary in delta by bisection on U_S - U_F (monotone non-increasing in delta)
        def root(f, lo=0.0, hi=50.0):
            if f(lo) <= 0: return 0.0
            if f(hi) > 0: return float('inf')
            for _ in range(60):
                m = (lo + hi) / 2
                lo, hi = (m, hi) if f(m) > 0 else (lo, m)
            return lo
        d2 = root(lambda x: v2(p['pi'], 0.8, qs, p['a'], p['b'], x)[1] - v2(p['pi'], 0.8, qs, p['a'], p['b'], x)[0])
        d3 = root(lambda x: v3(p['pi'], 0.8, qs, p['a'], p['b'], x, 0.2 * p['b'])[1] - v3(p['pi'], 0.8, qs, p['a'], p['b'], x, 0.2 * p['b'])[0])
        rows.append(dict(qS_or_qp=qs, v1_delta_star=ds, v1_delta_star_over_a=ds / p['a'],
                         v2_delta_star=d2, v3_delta_star=d3, v3_delta_star_over_a=d3 / p['a']))
    B[name] = rows
R['boundaries_qF_or_qc_0.8'] = B

# V2: equal inference -- does the delay's information let S beat F?
R['v2_equal_inference'] = {name: [dict(delta=dd, UF=v2(p['pi'], .8, .8, p['a'], p['b'], dd)[0], US=v2(p['pi'], .8, .8, p['a'], p['b'], dd)[1],
                                       policy={f'{k[0]},{k[1]}': v for k, v in v2(p['pi'], .8, .8, p['a'], p['b'], dd)[2].items()})
                                  for dd in (0.0, 0.1 * p['a'], 0.3 * p['a'])] for name, p in P.items()}

# --- 4. counterexamples ---
p = P['trench_like']
ce1 = dict(statement='V1, perfect inference qS=1: U_S = pi(a - delta qF) < 0 iff delta > a/qF', qF=0.8,
           threshold=p['a'] / 0.8, US_at_1p3a=v1(p['pi'], 0.8, 1.0, p['a'], p['b'], 1.3 * p['a'])[1])
lhs, rhs, ok = v3_contrarian_condition(p['pi'], 0.8, 0.9, p['a'], p['b'])
qp_star = rhs / (1 + rhs)
ce2 = dict(statement='V3 with delta >= a: S earns only in c=l cells (buy what the public signal rejects); needs LR_p > prior_odds_B * LR_c * b/a',
           LR_needed=rhs, qp_needed=qp_star,
           US_by_qp={str(q): v3(p['pi'], 0.8, q, p['a'], p['b'], 1.0 * p['a'], 0.2 * p['b'])[1] for q in (0.9, 0.95, 0.99, 0.995, 0.999)})
R['counterexamples'] = {'CE1': ce1, 'CE2': ce2}
R['cpu_s_used'] = time.process_time() - t0
json.dump(R, open(__file__.rsplit('/', 1)[0] + '/gt02_results.json', 'w'), indent=1, default=float)
print(json.dumps(R, indent=1, default=float))
