"""Deterministic tests for RC01 v1.1 execution timing (referee items 1-2). Run: python3 tests.py"""
import numpy as np
import rc01
from rc01 import Path, entries, blocks, STAKE, FEE, TXC, ABS

FAIL = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (f'  [{detail}]' if detail else ''))
    if not cond: FAIL.append(name)

def tok(slots, R1, buy=None, complete=None, age0=200.0, flow=5.0):
    n = len(slots); R1 = np.asarray(R1, float); k = 40.0 * 8e8
    return dict(mint='T', slot=np.asarray(slots, np.int64), ts=np.asarray(slots) * rc01.SLOT_S,
                buy=np.ones(n, bool) if buy is None else np.asarray(buy), R1=R1, R2=k / R1,
                age=age0 + (np.asarray(slots) - slots[0]) * rc01.SLOT_S, in10=np.full(n, flow), prev10=np.zeros(n),
                devsold=np.zeros(n, bool), agent=np.zeros(n, bool), sol=np.ones(n), idx=np.zeros(n),
                hour=1, mayhem=False, complete_slot=complete)

H = blocks(rc01.HOLD)
for lat in (1, 4):
    rc01.DATA_END_SLOT = 10**9
    # 1. referee case: dead token, nothing after entry. Fixed hold must execute 600 s later, at zero move.
    t = tok([1000, 1001], [40, 40])
    (tt, k, j, E), = entries([t], lat)
    p = Path(tt, k, j, E); x, Ex, st, D = p.exit_fixed(lat)
    want = STAKE * (1 - FEE) ** 2 - STAKE - 2 * TXC
    check(f'L{lat} dead token: fixed exit block = entry + 600 s + delay', Ex == E + H + lat and D == E + H, f'E={E} Ex={Ex}')
    check(f'L{lat} dead token: zero-move value', abs(p.net(x) - want) < 1e-12)
    # 2. every grid exit on a dead token executes no earlier than its time stop + delay
    g = p.exit_grid(lat); ok = True
    for (a, b, c), (x, Ex, st, D) in g.items():
        ok &= Ex == E + min(blocks(rc01.TSS[c]), H) + lat and D >= E
    check(f'L{lat} dead token: grid exits wait for time stop', ok)
    # 3. missing fill after signal: SL triggered by the last trade; execution at trigger block + delay
    t = tok([1000, 1001, 1010], [40, 40, 30], buy=[1, 1, 0])
    (tt, k, j, E), = entries([t], lat)
    p = Path(tt, k, j, E); g = p.exit_grid(lat); x, Ex, st, D = g[(0, 4, 4)]
    check(f'L{lat} SL on last trade: decision at its block, execution after delay', D == 1010 and Ex == 1010 + lat and x == p.n - 1)
    # 4. absorption window incomplete: sale is last trade; decision only at sale + Delta, execution after delay
    audit = []
    for c in ABS:
        x, Ex, st, D = p.exit_abs(lat, *c, audit=audit)
    ok = all(dd > s and Ex == dd + lat for (s, dd, Ex, i, m, x) in audit)
    check(f'L{lat} absorption: decision after window closes, execution after delay', ok and len(audit) > 0, f'n={len(audit)}')
    # 5. graduation before the exit block -> status graduated, never 'ok'
    t = tok([1000, 1001, 1100], [40, 60, 115], complete=1100)
    (tt, k, j, E), = entries([t], lat)
    p = Path(tt, k, j, E); x, Ex, st, D = p.exit_fixed(lat)
    check(f'L{lat} graduation during hold: status graduated', st == 'graduated', st)
    # 6. entry after completion is refused
    t = tok([1000, 1001], [40, 115], complete=1000)
    check(f'L{lat} no entry on completed curve', len(entries([t], lat)) == 0)
    # 7. terminal censoring: data window ends before the fixed exit block -> status window
    rc01.DATA_END_SLOT = 1000 + H // 2
    t = tok([1000, 1001], [40, 40])
    (tt, k, j, E), = entries([t], lat)
    p = Path(tt, k, j, E); x, Ex, st, D = p.exit_fixed(lat)
    check(f'L{lat} data window ends first: status window', st == 'window', st)
    rc01.DATA_END_SLOT = 10**9
    # 8. end-of-block convention: trades in the execution block are included, later blocks are not
    t = tok([1000, 1000 + lat, 1000 + lat, 1000 + lat + 1], [40, 41, 42, 50])
    (tt, k, j, E), = entries([t], lat)
    check(f'L{lat} entry state = last trade in block signal+delay', j == 2 and E == 1000 + lat, f'j={j}')
    # 9. random paths: every execution is at or after decision + delay, state never after execution block
    rng = np.random.default_rng(lat); ok = True; n = 0
    for _ in range(300):
        sl = np.sort(rng.choice(np.arange(1000, 1000 + 3 * H), size=rng.integers(2, 60), replace=False))
        R1 = 40 * np.exp(np.cumsum(rng.normal(0, 0.05, len(sl))))
        buy = rng.random(len(sl)) < 0.5
        cs = int(sl[-1]) if rng.random() < 0.2 else None
        t = tok(sl, R1, buy=buy, complete=cs)
        for (tt, k, j, E) in entries([t], lat):
            p = Path(tt, k, j, E)
            recs = [p.exit_fixed(lat)] + list(p.exit_grid(lat).values()) + [p.exit_abs(lat, *c) for c in ABS]
            for x, Ex, st, D in recs:
                n += 1
                ok &= (Ex == D + lat) and (D >= E) and (D <= p.D_cap) and (p.slot[x] <= Ex)
                ok &= not (st == 'ok' and cs is not None and cs <= Ex)
    check(f'L{lat} random paths: timing invariants on all exits', ok, f'{n} executions')

print('ALL TESTS PASS' if not FAIL else f'{len(FAIL)} FAILED: {FAIL}')
