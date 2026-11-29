"""RC01 barrier checks 1, 2, 5, 7 (structure only; no outcome statistics are printed)."""
import numpy as np, pickle
from rc01 import *

toks, excl = pickle.load(open('toks_rc01.pkl', 'rb'))
ok = True

# B2 zero-move round trip
t = dict(R1=np.array([40.0, 40.0, 40.0]), R2=np.array([8e8, 8e8, 8e8]), slot=np.array([1, 2, 3]), ts=np.array([0., 1., 700.]),
         buy=np.array([True, True, True]))
p = Path(t, 0, 1); want = STAKE * (1 - FEE) ** 2 - STAKE - 2 * TXC
b2 = abs(p.net(p.n - 1) - want) < 1e-12; print('B2 zero-move round trip', b2, p.net(p.n - 1), want); ok &= b2

# B5 dataset balance. v1 of this check (all trades) FAILED at 23.6%: diagnosed as the Mayhem agent, whose trades move
# virtual SOL ~10.8x the SOL paid (verified on chain, Ledger). v2 checks participant trades in separate transactions;
# agent transitions are reported, not hidden.
bad = tot = abad = atot = 0
for t in toks:
    dR = np.diff(t['R1']); s = t['sol'][1:]; b = t['buy'][1:]; ag = t['agent'][1:]
    si = (np.diff(t['slot']) == 0) & (np.diff(t['idx']) == 0)
    off = np.abs(dR - np.where(b, s, -s)) > 1e-6 + 0.02 * s
    m = ~ag & ~si; tot += m.sum(); bad += (off & m).sum(); atot += ag.sum(); abad += (off & ag).sum()
print(f'B5 participant trades: {bad}/{tot} off by >2% = {bad/tot:.2%} | agent trades off: {abad/atot:.1%} (expected, mechanism)')
b5 = bad / tot < 0.01; ok &= b5

# B1 temporal integrity on real entries/exits at LAT 1 and 4
for lat in (1, 4):
    ent = entries(toks, lat); viol = 0; audit = []
    for tk, k, j in ent[:2000]:
        assert j > k and tk['slot'][j] >= tk['slot'][k] + lat
        p = Path(tk, k, j)
        x, _ = p.exit_fixed(lat)
        g = p.exit_grid(lat)
        for c in ABS: p.exit_abs(lat, *c, audit=audit)
    for (s_sale, sd, s_fill, i, m, x) in audit:
        if not (sd >= s_sale and (s_fill is None or s_fill >= sd + lat) and (x is None or x > m)): viol += 1
    print(f'B1 LAT={lat}: entries {len(ent)}, absorption decisions audited {len(audit)}, violations {viol}')
    ok &= viol == 0

# B7 universe
print('B7 exclusions:', excl, '| tokens kept', len(toks), '| graduated-at-end (R1>=110):', sum(t['R1'][-1] >= 110 for t in toks))
print('ALL BARRIERS PASS' if ok else 'BARRIER FAILURE')
