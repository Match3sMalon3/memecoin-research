"""Summaries of gt07b_results.json (signal value, priority value, equilibrium counts). Run after gt07b.py."""
import json, os
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt07b_results.json')))
G = {(g['prio'], g['p0'], g['q0'], g['q1']): g for g in d['games']}
P0S = ['2/5', '9/20', '1/2']; QS = ['1/2', '3/5', '7/10', '4/5', '9/10']
out = {'equilibrium_counts': {}, 'symmetric': {}, 'signal_value_fair': {}, 'priority_value': {}, 'informed_vs_uninformed': {}}
for (prio, p0, q0, q1), g in G.items():
    out['equilibrium_counts'][f'{prio}|{p0}|{q0}|{q1}'] = [len(g['pure_NE']), len(g['mixed_NE'])]
for prio in ('fair', 'priority'):
    for p0 in P0S:
        for q in QS:
            g = G[(prio, p0, q, q)]
            out['symmetric'][f'{prio}|{p0}|{q}'] = dict(pure=g['pure_NE'], pure_payoffs=g['pure_payoffs'],
                                                       mixed=[(m['sigma0'], m['sigma1'], m['payoff']) for m in g['mixed_NE']])
for p0 in P0S:
    for q1 in QS:
        out['signal_value_fair'][f'{p0}|q1={q1}'] = {q0: G[('fair', p0, q0, q1)]['p0_payoff_range'] for q0 in QS}
    for q in QS:
        a, b = G[('fair', p0, q, q)]['p0_payoff_range'], G[('priority', p0, q, q)]['p0_payoff_range']
        out['priority_value'][f'{p0}|q={q}'] = dict(fair=a, priority=b, gain_min=b[0] - a[1], gain_max=b[1] - a[0])
    for q in QS[1:]:
        g = G[('fair', p0, q, '1/2')]
        out['informed_vs_uninformed'][f'{p0}|q0={q},q1=1/2'] = dict(p0_range=g['p0_payoff_range'], p1_range=g['p1_payoff_range'], pure=g['pure_NE'])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt07b_summary.json'), 'w'), indent=1)
