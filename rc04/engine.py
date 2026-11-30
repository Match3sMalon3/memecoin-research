"""RC04-B shared execution engine (spec v1 + A1). One engine for every exit; canonical valuation, simulated
information feed for detection. Units: slots (0.2163 s, D14); SOL.

Assumptions recorded in the Ledger: A6 stochastic failure = slippage-type failures (custom 6002/6003/6042) of
participant curve trades on 15 Oct, by side, coin type and volatility tertile of the 50-slot bucket; A7 PumpSwap fee
0.30% (0.20% LP + 0.05% protocol documented, + 0.05% creator assumed); pool impact of our own position ignored;
pool attempts use the curve's high-volatility sell failure rate.
"""
import numpy as np, math

SLOT_S = 0.2163; STAKE = 0.5; FEE = 0.0125; S = STAKE * (1 - FEE); ATT = 0.001; POOL_FEE = 0.0125   # D18: canonical SellEvents charge 0.43-1.25% (lp+protocol+creator); upper bound used
HOLD = 600.0; GRACE = 60.0; MAX_EXIT_ATTEMPTS = 20; MAX_ENTRY_ATTEMPTS = 3
RISE, WIN, SHARE = 0.10, 10, 0.90
def blocks(sec): return int(math.ceil(sec / SLOT_S))


class Cfg:
    def __init__(self, delay_sampler, exec_blocks=2, order='end', liquidity='fails', failures=True, x2=(0.15, 3.0, 15)):
        self.delay = delay_sampler; self.xb = exec_blocks; self.order = order; self.liq = liquidity
        self.fail = failures; self.x2 = x2


class Coin:
    """canonical arrays for one coin; block-level aggregates for the information feed"""
    def __init__(self, t, pool, vol_bucket_tertile, p_fail, agent_coin):
        self.t = t; self.sl = t['slot']; self.R1 = t['R1']; self.R2 = t['R2']; self.R3 = t['R3']; self.cs = t.get('complete_slot')
        self.pool = pool; self.agent_coin = agent_coin; self.vt = vol_bucket_tertile; self.pf = p_fail
        lp = np.log(self.R1 / self.R2); d = np.diff(lp, prepend=lp[0]); ag = t['agent']
        self.blk, first = np.unique(self.sl, return_index=True)
        last = np.r_[first[1:], len(self.sl)] - 1
        self.b_last = last
        self.b_dag = np.add.reduceat(np.where(ag, d, 0.0), first); self.b_dpa = np.add.reduceat(np.where(~ag, d, 0.0), first)
        self.b_aag = np.add.reduceat(np.where(ag, np.abs(d), 0.0), first); self.b_apa = np.add.reduceat(np.where(~ag, np.abs(d), 0.0), first)

    def state(self, E, order):
        """index of the curve state our trade executes against in block E"""
        return int(np.searchsorted(self.sl, E, 'right' if order == 'end' else 'left')) - 1

    def p(self, side, E):
        if not self.pf: return 0.0
        return self.pf[(side, self.agent_coin, self.vt(E))]


def detect_feed(coin, rng, cfg, t0_slot, t_end_slot, rule, T=None):
    """First detection time (fractional slot) of `rule` on the information feed between t0 and t_end.
    Each block becomes visible at slot + delay (drawn per block); rule is evaluated on received blocks only,
    whenever a block arrives, using the latest received block as 'now'."""
    lo = np.searchsorted(coin.blk, t0_slot - WIN, 'right'); hi = np.searchsorted(coin.blk, t_end_slot, 'right')
    if hi <= lo: return None, None
    idx = np.arange(lo, hi); arr = coin.blk[idx] + cfg.delay(rng, len(idx)) / SLOT_S
    order = np.argsort(arr, kind='stable'); recv = np.zeros(hi - lo, bool); best = -1
    for o in order:
        a = arr[o]
        if a >= t_end_slot: break
        recv[o] = True; best = max(best, o)
        B = coin.blk[idx[best]]
        if B <= t0_slot: continue
        hit = rule(coin, idx, recv, best, B, T)
        if hit: return a, idx[best]
    return None, None


def rally_rule(coin, idx, recv, best, B, T):
    lo = idx[0]; j0 = int(np.searchsorted(coin.blk, B - WIN, 'right')) - lo; j1 = best + 1   # received blocks in (B-10, B]
    m = recv[j0:j1]; g = slice(lo + j0, lo + j1)
    ag = coin.b_aag[g][m].sum(); ab = ag + coin.b_apa[g][m].sum()
    tot = coin.b_dag[g][m].sum() + coin.b_dpa[g][m].sum()
    return tot >= RISE and ab > 0 and ag / ab >= SHARE


def make_sltp_rule(entry_value, sl, tp):
    def rule(coin, idx, recv, best, B, T):
        i = coin.b_last[idx[best]]
        v = (coin.R1[i] + S) * T / coin.R2[i]
        return v <= entry_value * (1 - sl) or v >= entry_value * (1 + tp)
    return rule


def enter(coin, rng, cfg, k):
    """entry signal at canonical trade k -> (ok, T, entry_block, entry_value, costs, attempts)"""
    a = coin.sl[k] + cfg.delay(rng, 1)[0] / SLOT_S; E = int(math.ceil(a)) + cfg.xb; cost = 0.0
    for att in range(MAX_ENTRY_ATTEMPTS):
        if coin.cs is not None and coin.cs <= E: return False, 0, E, 0, cost, att
        cost += ATT
        if rng.random() < coin.p('buy', E): E += 1; continue
        i = coin.state(E, cfg.order)
        if i < 0: E += 1; continue
        T = coin.R2[i] * S / (coin.R1[i] + S); coin._last_entry_idx = i
        return True, T, E, (coin.R1[i] + S) * T / coin.R2[i], cost, att + 1
    return False, 0, E, 0, cost, MAX_ENTRY_ATTEMPTS


def liquidate(coin, rng, cfg, T, D, deadline):
    """sell all T: decision at fractional slot D -> (proceeds, costs, status, exec_block, attempts)"""
    E = int(math.ceil(D)) + cfg.xb; cost = 0.0; att = 0
    while att < MAX_EXIT_ATTEMPTS and E <= deadline:
        if coin.cs is not None and coin.cs <= E:                       # curve completed: own migration pool
            ps = coin.pool
            if ps is None: return 0.0, cost, 'graduated_no_pool', E, att
            j = np.searchsorted(ps['slot'], E, 'right')                 # reserves before the first pool trade after E
            if j == 0: E += 1; continue                                  # pool not trading yet: wait (no attempt)
            if j >= len(ps['slot']): j = len(ps['slot']) - 1            # no later trade: last known state
            att += 1; cost += ATT
            if cfg.fail and coin.pf and rng.random() < coin.pf[('sell', coin.agent_coin, 2)]: E += 1; continue
            C, Q = ps['coin'][j], ps['quote'][j]
            return Q * T / (C + T) * (1 - POOL_FEE), cost, 'pool', E, att
        i = coin.state(E, cfg.order)
        q = (coin.R1[i] + S) * T / coin.R2[i]; cap = coin.R3[i] + S
        att += 1; cost += ATT
        if q > cap:
            if cfg.liq == 'fails': E += 1; continue                    # deterministic liquidity failure
            q = cap                                                      # hypothetical capped sale
        if rng.random() < coin.p('sell', E): E += 1; continue           # stochastic failure
        coin._last_exit_idx = i
        return q * (1 - FEE), cost, 'curve', E, att
    return 0.0, cost, 'terminal_unsold', E, att


def run_position(coin, k, rng_seed, cfg, x5_durations):
    """all exits for one entry; same random draws for the entry across exits"""
    out = {}
    rng = np.random.default_rng(rng_seed)
    ok, T, Ee, v0, ce, ae = enter(coin, rng, cfg, k)
    if not ok:
        for x in ('X1', 'X2', 'X3', 'X4', 'X5'): out[x] = dict(net=-ce, status='no_entry', dur=0.0, entry_attempts=ae)
        return out
    end = Ee + blocks(HOLD); deadline = Ee + blocks(HOLD + GRACE)
    sl, tp, ts_ = cfg.x2
    decisions = {'X1': float(end)}
    d2, _ = detect_feed(coin, np.random.default_rng(rng_seed + 2), cfg, Ee, min(end, Ee + blocks(ts_)), make_sltp_rule(v0, sl, tp), T)
    decisions['X2'] = d2 if d2 is not None else float(min(end, Ee + blocks(ts_)))
    decisions['X3'] = Ee + np.random.default_rng(rng_seed + 3).uniform(0, blocks(HOLD))
    d4, _ = detect_feed(coin, np.random.default_rng(rng_seed + 4), cfg, Ee, end, rally_rule)
    decisions['X4'] = d4 if d4 is not None else float(end)
    if x5_durations is not None:
        decisions['X5'] = Ee + min(float(np.random.default_rng(rng_seed + 5).choice(x5_durations)), blocks(HOLD))
    for x, D in decisions.items():
        r = np.random.default_rng(rng_seed + 100 + int(x[1]))
        pr, cx, st, Ex, ax = liquidate(coin, r, cfg, T, D, deadline)
        out[x] = dict(net=pr - STAKE - ce - cx, status=st, dur=(D - Ee), fired=(x == 'X4' and d4 is not None),
                      entry_idx=getattr(coin, '_last_entry_idx', -1), exit_idx=(getattr(coin, '_last_exit_idx', -1) if st == 'curve' else -1),
                      T=T, entry_cost=ce, exit_cost=cx, proceeds=pr,
                      exit_attempts=ax, entry_attempts=ae, unsold_tokens=(T if st == 'terminal_unsold' else 0.0))
    return out
