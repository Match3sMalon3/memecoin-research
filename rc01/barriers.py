"""RC01 v1.1 structural barrier checks (B1, B2, B5, B7). No outcome statistics are printed."""
import numpy as np, pickle, subprocess, sys
import rc01
from rc01 import *

toks, excl = pickle.load(open('toks_rc01.pkl', 'rb'))
rc01.DATA_END_SLOT = int(max(t['slot'][-1] for t in toks))
ok = True

r = subprocess.run([sys.executable, 'tests.py'], capture_output=True, text=True)
print('deterministic tests:', r.stdout.strip().splitlines()[-1]); ok &= 'ALL TESTS PASS' in r.stdout

# B2 zero-move round trip on a real-shaped path
t = dict(R1=np.array([40.0, 40.0]), R2=np.array([8e8, 8e8]), slot=np.array([1, 2]), buy=np.array([True, True]))
p = Path(t, 0, 0, 2); want = STAKE * (1 - FEE) ** 2 - STAKE - 2 * TXC
b2 = abs(p.net(p.n - 1) - want) < 1e-12; print('B2 zero-move round trip', b2); ok &= b2

# B5 participant-trade reserve consistency (agent trades reported separately; mechanism in LEDGER)
bad = tot = abad = atot = 0
for t in toks:
    dR = np.diff(t['R1']); s = t['sol'][1:]; b = t['buy'][1:]; ag = t['agent'][1:]
    si = (np.diff(t['slot']) == 0) & (np.diff(t['idx']) == 0)
    off = np.abs(dR - np.where(b, s, -s)) > 1e-6 + 0.02 * s
    m = ~ag & ~si; tot += m.sum(); bad += (off & m).sum(); atot += ag.sum(); abad += (off & ag).sum()
print(f'B5 participant trades off by >2%: {bad/tot:.2%} | agent trades off: {abad/atot:.1%} (mechanism)'); ok &= bad / tot < 0.01

# B1 temporal integrity on ALL real entries and ALL exits (fixed, 125 grid, 12 absorption)
for lat in (1, 4, 10, 33, 51):
    viol = n = 0; status = {}
    for tk, k, j, E in entries(toks, lat):
        if not (E == tk['slot'][k] + lat and tk['slot'][j] <= E and j >= k): viol += 1
        p = Path(tk, k, j, E)
        recs = [p.exit_fixed(lat)] + list(p.exit_grid(lat).values()) + [p.exit_abs(lat, *c) for c in ABS]
        for x, Ex, st, D in recs:
            n += 1; status[st] = status.get(st, 0) + 1
            if not (Ex == D + lat and E <= D <= p.D_cap and p.slot[x] <= Ex): viol += 1
            if st == 'ok' and p.cs is not None and p.cs <= Ex: viol += 1
    print(f'B1 LAT={lat}: executions checked {n}, violations {viol}, status {status}'); ok &= viol == 0

print('B7 exclusions:', excl, '| tokens', len(toks), '| curves completing on 15 Oct:', sum(t['complete_slot'] is not None for t in toks))
print('ALL BARRIERS PASS' if ok else 'BARRIER FAILURE')
