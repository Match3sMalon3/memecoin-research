"""RC01 — exit isolation with sell absorption (BRIEF v1.1 section 6). Development data: 15 Oct 2026.

Pre-declared design (written before any RC01 outcome was computed):
  Universe   all SOL-quoted bonding-curve tokens launched 00-20 UTC 15 Oct (paths.parquet); graduated tokens
             valued at their last curve state (flagged, counted).
  Entry E0   first trade k with token age in [120,600) s, NON-AGENT buy SOL in (t-10,t] >= 2.0,
             that flow >= flow in (t-20,t-10], creator has not sold. Fill: first trade strictly after k
             in a block >= slot[k]+LAT. Stake 0.5 SOL. Identical for every exit.
  Costs      1.25% per side on the curve; 0.001 SOL per transaction (2 per round trip).
  Max hold   600 s after the fill for every exit.
  X1 fixed   sell signal at first state with elapsed >= 600 s (or end of path).
  X2 SL/TP/TS  125-combination grid (SLS x TPS x TSS, TS <= 600); best chosen on EVEN launch hours.
  X3 absorption  qualifying sale i: a sell with V(i)/V(i-1) <= 1-dmin. A(D) = (V(m)-V(i))/(V(i-1)-V(i)),
             m = last state with slot <= slot_i + D. Decision at block slot_i+D; exit if A < theta.
             Grid D in {2,5,10} blocks, dmin in {0.02,0.05}, theta in {0.25,0.5} (12); best on EVEN hours.
  Endpoint   paired difference in net SOL per entry, exit minus X1, evaluated on ODD hours.
  Delays     LAT = 1 and 4 blocks; selection done separately per delay. LAT 0 not run.
"""
import numpy as np, pickle, itertools, json, sys

STAKE = 0.5; FEE = 0.0125; TXC = 0.001; HOLD = 600.0
SLS = [0.05, 0.10, 0.15, 0.25, 0.40]; TPS = [0.10, 0.25, 0.50, 1.00, 3.00]; TSS = [15, 30, 60, 180, 600]
ABS = [(d, m, th) for d in (2, 5, 10) for m in (0.02, 0.05) for th in (0.25, 0.5)]


def fill_at(slot, k, lat, lo=None):
    """first trade index > k (and >= lo) whose slot >= slot[k] + lat; None if none"""
    i = max(k + 1, np.searchsorted(slot, slot[k] + lat, 'left'))
    if lo is not None: i = max(i, lo)
    return i if i < len(slot) else None


def fill_slot(slot, s_dec, lat, after):
    """first trade index > after with slot >= s_dec + lat"""
    i = max(after + 1, np.searchsorted(slot, s_dec + lat, 'left'))
    return i if i < len(slot) else None


def entries(toks, lat, rng=None):
    out = []
    for t in toks:
        a = t['age']
        if rng is None:
            m = (a >= 120) & (a < 600) & (t['in10'] >= 2.0) & (t['in10'] >= t['prev10']) & ~t['devsold']
            k = int(np.argmax(m))
            if not m[k]: continue
        else:  # random-entry baseline: uniform trade in same age window, tokens with E0 eligibility window
            w = np.flatnonzero((a >= 120) & (a < 600))
            if len(w) == 0: continue
            k = int(rng.choice(w))
        j = fill_at(t['slot'], k, lat)
        if j is None: continue
        out.append((t, k, j))
    return out


class Path:
    """value of selling the whole position at each state from fill j onward (pre-exit-fee), with our own impact"""
    def __init__(self, t, k, j, ratio_override=None):
        s = STAKE * (1 - FEE); self.s = s
        R1, R2 = t['R1'], t['R2']
        T = R2[j] * s / (R1[j] + s)
        self.slot = t['slot'][j:]; self.ts = t['ts'][j:]; self.buy = t['buy'][j:]
        self.V = (R1[j:] + s) * T / R2[j:] if ratio_override is None else s * ratio_override
        self.el = self.ts - self.ts[0]; self.n = len(self.V); self.k = k; self.j = j
        self.sigslot = t['slot'][k]

    def net(self, x):
        return self.V[x] * (1 - FEE) - STAKE - 2 * TXC

    def exit_fixed(self, lat):
        k = np.argmax(self.el >= HOLD)
        if self.el[k] < HOLD: return self.n - 1, 'end'
        x = fill_at(self.slot, k, lat); return (self.n - 1, 'end') if x is None else (x, 'sig')

    def hold_cap(self):
        k = np.argmax(self.el >= HOLD); return k if self.el[k] >= HOLD else self.n

    def exit_grid(self, lat):
        """all 125 SL/TP/TS exits -> array of exit indices"""
        r = self.V / self.s; n = self.n
        def first(m):
            k = np.argmax(m); return k if m[k] else n
        ksl = [first(r <= 1 - x) for x in SLS]; ktp = [first(r >= 1 + x) for x in TPS]
        kts = [first(self.el >= x) for x in TSS]
        out = np.empty((5, 5, 5), int)
        for a, b, c in itertools.product(range(5), range(5), range(5)):
            k = min(ksl[a], ktp[b], kts[c])
            if k >= n: out[a, b, c] = n - 1
            else:
                x = fill_at(self.slot, k, lat); out[a, b, c] = n - 1 if x is None else x
        return out

    def exit_abs(self, lat, D, dmin, th, audit=None):
        cap = self.hold_cap(); V = self.V; sl = self.slot
        best = None  # (decision_slot, exit_index)
        for i in range(1, min(cap, self.n)):
            if self.buy[i] or V[i] > V[i - 1] * (1 - dmin): continue
            sd = sl[i] + D
            if best is not None and sd >= best[0]: break      # later decisions cannot pre-empt
            m = np.searchsorted(sl, sd, 'right') - 1            # last state with slot <= slot_i + D
            A = (V[m] - V[i]) / (V[i - 1] - V[i])
            if A < th:
                x = fill_slot(sl, sd, lat, max(m, i))
                if audit is not None: audit.append((sl[i], sd, None if x is None else sl[x], i, m, x))
                best = (sd, self.n - 1 if x is None else x)
        if best is None or best[1] > (cap if cap < self.n else self.n - 1):
            return self.exit_fixed(lat)[0], False
        return best[1], True


def run(toks, lat, rng=None, shuffle_rng=None):
    ent = entries(toks, lat, rng)
    rows = []
    for t, k, j in ent:
        ro = None
        if shuffle_rng is not None:      # leakage null: permute post-fill log-increments of V
            p0 = Path(t, k, j); r = p0.V / p0.s
            inc = np.diff(np.log(r)); shuffle_rng.shuffle(inc)
            ro = np.exp(np.concatenate([[np.log(r[0])], np.log(r[0]) + np.cumsum(inc)]))
        p = Path(t, k, j, ro)
        x1, _ = p.exit_fixed(lat); g = p.exit_grid(lat)
        ab = np.array([p.exit_abs(lat, *c)[0] for c in ABS])
        V = p.V
        rows.append(dict(hour=t['hour'], mayhem=t['mayhem'], mint=t['mint'],
                         n1=p.net(x1), n2=V[g] * (1 - FEE) - STAKE - 2 * TXC, n3=V[ab] * (1 - FEE) - STAKE - 2 * TXC,
                         grad=t['R1'][-1] >= 110, exits=(x1, ab)))
    return rows


def select(rows):
    """select X2 and X3 on even hours (max mean paired diff vs X1); return indices and odd-hour stats"""
    ev = [r for r in rows if r['hour'] % 2 == 0]; od = [r for r in rows if r['hour'] % 2 == 1]
    d2e = np.array([r['n2'] - r['n1'] for r in ev]).mean(0); d3e = np.array([r['n3'] - r['n1'] for r in ev]).mean(0)
    i2 = np.unravel_index(np.argmax(d2e), d2e.shape); i3 = int(np.argmax(d3e))
    return i2, i3, d2e, d3e, ev, od
