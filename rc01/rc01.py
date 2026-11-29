"""RC01 v1.1 — exit isolation with sell absorption (BRIEF v1.1 section 6). v1.0 is preserved in v1_0/ and tag rc01-v1.0.

Changes from v1.0 (recorded against the frozen spec; see docs/RC01-frozen-spec.md "Amendments"):
  D09  v1.0 returned the final recorded state whenever no fill existed after a decision, so a 600 s hold could
       "exit" one second after entry. v1.1 makes every decision a block number and executes in block
       E = decision + delay. The executed state is the last recorded trade with slot <= E (end-of-block
       convention: trades in block E are concurrent, never information). If no trade exists after the decision
       the curve is unchanged, so the last state is the true price at E, provided the curve has not completed
       and E is inside the data window.
  Status of every execution: 'ok', 'graduated' (curve completed at or before E: cannot sell on the curve;
       valued at last curve state under assumption A3 and reported separately), 'window' (E after the data
       end: censored, excluded).
  Time-based rules (fixed hold, time stop) are converted to blocks with SLOT_S, measured on the same data.
  Entry uses the same end-of-block convention.

Pre-declared design otherwise unchanged from v1.0: universe, entry E0, costs, max hold 600 s, three exits,
parameter grids, selection on EVEN launch hours, endpoint on ODD hours, delays.
"""
import numpy as np, itertools, math

STAKE = 0.5; FEE = 0.0125; TXC = 0.001; HOLD = 600.0
SLOT_S = 0.2163            # seconds per block on 15 Oct 2026: (max ts - min ts) / (max slot - min slot) over launches
SLS = [0.05, 0.10, 0.15, 0.25, 0.40]; TPS = [0.10, 0.25, 0.50, 1.00, 3.00]; TSS = [15, 30, 60, 180, 600]
ABS = [(d, m, th) for d in (2, 5, 10) for m in (0.02, 0.05) for th in (0.25, 0.5)]
DATA_END_SLOT = None       # set by caller (last slot in the dataset)


def blocks(sec):
    return int(math.ceil(sec / SLOT_S))


def state_at(slot, E):
    """index of the last recorded trade with slot <= E (end-of-block convention)"""
    return int(np.searchsorted(slot, E, 'right')) - 1


def entries(toks, lat, rng=None):
    out = []
    for t in toks:
        a = t['age']
        if rng is None:
            m = (a >= 120) & (a < 600) & (t['in10'] >= 2.0) & (t['in10'] >= t['prev10']) & ~t['devsold']
            k = int(np.argmax(m))
            if not m[k]: continue
        else:
            w = np.flatnonzero((a >= 120) & (a < 600))
            if len(w) == 0: continue
            k = int(rng.choice(w))
        E = int(t['slot'][k]) + lat
        cs = t.get('complete_slot')
        if cs is not None and cs <= E: continue          # cannot buy on a completed curve
        if DATA_END_SLOT is not None and E > DATA_END_SLOT: continue
        j = state_at(t['slot'], E)
        out.append((t, k, j, E))
    return out


class Path:
    def __init__(self, t, k, j, E, ratio_override=None):
        s = STAKE * (1 - FEE); self.s = s
        R1, R2 = t['R1'], t['R2']
        T = R2[j] * s / (R1[j] + s)
        self.slot = t['slot'][j:]; self.buy = t['buy'][j:]; self.n = len(self.slot)
        self.V = (R1[j:] + s) * T / R2[j:] if ratio_override is None else s * ratio_override
        self.E_entry = E; self.k = k; self.j = j
        self.cs = t.get('complete_slot')
        self.D_cap = E + blocks(HOLD)                     # fixed-hold decision block

    def net(self, x):
        return self.V[x] * (1 - FEE) - STAKE - 2 * TXC

    def execute(self, D, lat):
        """decision at end of block D -> (state index, execution block, status)"""
        E = int(D) + lat
        x = state_at(self.slot, E)
        if self.cs is not None and self.cs <= E: st = 'graduated'
        elif DATA_END_SLOT is not None and E > DATA_END_SLOT: st = 'window'
        else: st = 'ok'
        return max(x, 0), E, st

    def exit_fixed(self, lat):
        return self.execute(self.D_cap, lat) + (self.D_cap,)

    def exit_grid(self, lat):
        """all 125 SL/TP/TS exits -> list of (x, E, status, D)"""
        r = self.V / self.s; sl = self.slot
        live = sl < self.D_cap                            # trades observed before the hold cap
        def first_slot(mask):
            m = mask & live; k = int(np.argmax(m)); return int(sl[k]) if m[k] else None
        dsl = [first_slot(r <= 1 - x) for x in SLS]; dtp = [first_slot(r >= 1 + x) for x in TPS]
        dts = [self.E_entry + blocks(x) for x in TSS]
        out = {}
        for a, b, c in itertools.product(range(5), range(5), range(5)):
            cand = [d for d in (dsl[a], dtp[b], dts[c]) if d is not None]
            D = min(min(cand), self.D_cap)
            out[(a, b, c)] = self.execute(D, lat) + (D,)
        return out

    def exit_abs(self, lat, Dlt, dmin, th, audit=None):
        V = self.V; sl = self.slot
        for i in range(1, self.n):
            if sl[i] >= self.D_cap: break
            if self.buy[i] or V[i] > V[i - 1] * (1 - dmin): continue
            D = int(sl[i]) + Dlt
            if D >= self.D_cap: break                        # decision would come after the hold cap
            m = state_at(sl, D)
            A = (V[m] - V[i]) / (V[i - 1] - V[i])
            if A < th:
                res = self.execute(D, lat) + (D,)
                if audit is not None: audit.append((int(sl[i]), D, res[1], i, m, res[0]))
                return res
        return self.exit_fixed(lat)


def run(toks, lat, rng=None, shuffle_rng=None):
    rows = []
    for t, k, j, E in entries(toks, lat, rng):
        ro = None
        if shuffle_rng is not None:
            p0 = Path(t, k, j, E); r = p0.V / p0.s
            inc = np.diff(np.log(r)); shuffle_rng.shuffle(inc)
            ro = np.exp(np.concatenate([[np.log(r[0])], np.log(r[0]) + np.cumsum(inc)]))
        p = Path(t, k, j, E, ro)
        f = p.exit_fixed(lat); g = p.exit_grid(lat); ab = [p.exit_abs(lat, *c) for c in ABS]
        V = p.V
        n2 = np.empty((5, 5, 5)); s2 = np.empty((5, 5, 5), dtype=object)
        for key, (x, _, st, _) in g.items(): n2[key] = p.net(x); s2[key] = st
        rows.append(dict(hour=t['hour'], mayhem=t['mayhem'], mint=t['mint'],
                         n1=p.net(f[0]), s1=f[2], n2=n2, s2=s2,
                         n3=np.array([p.net(a[0]) for a in ab]), s3=[a[2] for a in ab]))
    return rows


def usable(rows, i2=None, i3=None, exclude_graduated=False):
    """drop rows whose relevant executions are censored by the data window (and optionally graduated)"""
    bad = {'window'} | ({'graduated'} if exclude_graduated else set())
    out = []
    for r in rows:
        sts = [r['s1']] + ([r['s2'][i2]] if i2 is not None else list(r['s2'].ravel())) + \
              ([r['s3'][i3]] if i3 is not None else r['s3'])
        if not (set(sts) & bad): out.append(r)
    return out


def select(rows):
    ev = [r for r in rows if r['hour'] % 2 == 0]; od = [r for r in rows if r['hour'] % 2 == 1]
    evu = usable(ev)
    d2e = np.array([r['n2'] - r['n1'] for r in evu]).mean(0); d3e = np.array([r['n3'] - r['n1'] for r in evu]).mean(0)
    i2 = np.unravel_index(np.argmax(d2e), d2e.shape); i3 = int(np.argmax(d3e))
    return i2, i3, d2e, d3e, ev, od
