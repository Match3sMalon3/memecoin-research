"""GT-06 referee corrections (Issue #2, item 2). Imports the registered model unchanged.
Run: python3 -I gt/gt06_corrections.py -> gt/gt06_corrections.json"""
from fractions import Fraction as F
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gt06_exit as m

t0 = time.process_time()
out = {}


def walk(N=m.N):
    """All histories with exact reserve path and belief."""
    for t in range(N + 1):
        for h in m.histories(t):
            R, p, path = m.W0, m.P0, [m.W0]
            for mv in h:
                pu, pup, pdn = m.step(p)
                R, p = (R + m.D, pup) if mv else (max(F(30), R - m.D), pdn)
                path.append(R)
            yield t, h, R, p, tuple(path)


# (a) Reproduce registered outputs exactly (excluding CPU timing).
reg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt06_results.json')))
for v in ('V1', 'V2'):
    r = m.run(v)
    for k in ('optimal', 'sell_now', 'fixed_target_2x', 'would_i_buy_now'):
        assert float(r[k]) == reg[v][k], (v, k)
out['reproduced_registered_values'] = True

# (b) Floor identifiability: is the move sequence a function of the observed reserve path?
paths = {}
for t, h, R, p, path in walk():
    paths.setdefault((t, path), set()).add(h)
out['reserve_path_identifies_moves'] = all(len(v) == 1 for v in paths.values())
out['floor_states_visited'] = sum(1 for t, h, R, p, path in walk() if R == 30)

res = {}
for v in ('V1', 'V2'):
    V, sell, cont, B2, B3 = m.make(v)
    rec = dict(containment_violations=0, ties=0, states=0)
    # (c) Actual containment assertion: B3 holds  =>  optimal hold is weakly optimal (cont_opt >= sell).
    for t, h, R, p, _ in walk():
        if t == m.N:
            continue
        rec['states'] += 1
        sv = sell(R, p); c_opt = cont(t, R, p, V); bc = m.buy_cost(R + m.d)
        b3_holds = bc is not None and cont(t, R, p, B3) >= bc
        if b3_holds:
            if c_opt < sv:
                rec['containment_violations'] += 1
            if c_opt == sv:
                rec['ties'] += 1
    assert rec['containment_violations'] == 0

    # (d) Strict value dominance from the initial state: probability, along B3's own path,
    # of a state where B3's action has strictly positive advantage (V_opt - Q_opt(action) > 0).
    def b3_action(t, R, p):
        if t == m.N:
            return 'sell'
        bc = m.buy_cost(R + m.d)
        return 'hold' if (bc is not None and cont(t, R, p, B3) >= bc) else 'sell'
    frontier = {(m.W0, m.P0): F(1)}
    prob_strict = F(0); perf_diff = F(0)
    for t in range(m.N + 1):
        nxt = {}
        for (R, p), w in frontier.items():
            a = b3_action(t, R, p)
            q_a = sell(R, p) if a == 'sell' else cont(t, R, p, V)
            adv = V(t, R, p) - q_a
            assert adv >= 0
            if adv > 0:
                prob_strict += w
            perf_diff += w * adv
            if a == 'hold':
                pu, pup, pdn = m.step(p)
                for key, pr in (((R + m.D, pup), pu), ((max(F(30), R - m.D), pdn), 1 - pu)):
                    nxt[key] = nxt.get(key, F(0)) + w * pr
        frontier = nxt
    gap = V(0, m.W0, m.P0) - B3(0, m.W0, m.P0)
    assert perf_diff == gap            # performance-difference identity, exact
    rec.update(value_gap_opt_minus_B3=float(gap), prob_strict_loss_on_B3_path=float(prob_strict),
               performance_difference_identity_exact=True, b3_action_t0=b3_action(0, m.W0, m.P0))

    # (e) CE-C labelling: is the reported sell value L(R) or expected queued proceeds?
    R, p = F(50), F(2, 3)
    rec['ceC_check'] = dict(L_at_R=float(m.L(R + m.d)), sell_value_used=float(sell(R, p)),
                            sell_value_is_expected_queued=bool(v == 'V2' and sell(R, p) != m.L(R + m.d)))
    res[v] = rec
out['variants'] = res
out['cpu_seconds'] = time.process_time() - t0
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gt06_corrections.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
