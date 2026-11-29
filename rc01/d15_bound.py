"""D15 bound (sensitivity, no selection): executions whose curve completed before the exit block are valued at
total loss (lower bound) instead of the last curve mark (A3, upper bound). Uses frozen v1.1 parameters."""
import numpy as np, pickle, json
import rc01
from rc01 import *
toks, _ = pickle.load(open('toks_rc01.pkl', 'rb')); rc01.DATA_END_SLOT = int(max(t['slot'][-1] for t in toks))
LOSS = -STAKE - 2 * TXC; out = {}
for lat in (1, 4, 10, 33, 51):
    fz = json.load(open(f'results_v1.1/frozen_v1.1_lat{min(lat,4) if lat in (1,4) else 4}.json'))
    i2 = (SLS.index(fz['X2']['SL']), TPS.index(fz['X2']['TP']), TSS.index(fz['X2']['TS'])); i3 = ABS.index(tuple(fz['X3'].values()))
    od = usable([r for r in run(toks, lat) if r['hour'] % 2 == 1], i2, i3)
    def v(r, which):
        if which == 1: return LOSS if r['s1'] == 'graduated' else r['n1']
        if which == 2: return LOSS if r['s2'][i2] == 'graduated' else r['n2'][i2]
        return LOSS if r['s3'][i3] == 'graduated' else r['n3'][i3]
    n1 = np.array([v(r, 1) for r in od]); n2 = np.array([v(r, 2) for r in od]); n3 = np.array([v(r, 3) for r in od])
    g = sum(r['s1'] == 'graduated' for r in od)
    out[lat] = dict(n=len(od), fixed_graduated=int(g), X1=float(n1.mean()), X2_minus_X1=float((n2 - n1).mean()), X3_minus_X1=float((n3 - n1).mean()))
    print(lat, {k: (round(x, 4) if isinstance(x, float) else x) for k, x in out[lat].items()})
json.dump(out, open('results_v1.1/d15_lower_bound.json', 'w'), indent=1)
