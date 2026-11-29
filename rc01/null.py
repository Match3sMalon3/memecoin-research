"""RC01 v1.1 leakage null: time-shuffled V increments per entry; selection on even hours repeated inside each run."""
import numpy as np, pickle, json, sys
from multiprocessing import Pool
import rc01
from rc01 import *
toks, _ = pickle.load(open('toks_rc01.pkl', 'rb'))
rc01.DATA_END_SLOT = int(max(t['slot'][-1] for t in toks))
def one(args):
    lat, seed = args
    rows = run(toks, lat, shuffle_rng=np.random.default_rng(seed))
    i2, i3, d2e, d3e, ev, od = select(rows); od = usable(od, i2, i3)
    return lat, seed, float(np.mean([r['n2'][i2] - r['n1'] for r in od])), float(np.mean([r['n3'][i3] - r['n1'] for r in od]))
if __name__ == '__main__':
    N = int(sys.argv[1]); jobs = [(l, s) for l in (1, 4) for s in range(N)]
    with Pool(2) as p: res = p.map(one, jobs)
    json.dump(res, open('results_v1.1/null_v1.1.json', 'w'))
