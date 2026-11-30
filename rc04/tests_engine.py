"""Deterministic tests for the RC04-B engine (barriers): timing, information feed, liquidity, failures, pool, terminal."""
import numpy as np, engine as en
FAIL = []
def check(n, c, d=''):
    print(('PASS ' if c else 'FAIL ') + n + (f' [{d}]' if d else '')); FAIL.append(n) if not c else None
zero = lambda rng, n: np.zeros(n)
def coin(slots, R1, R3=None, agent=None, cs=None, pool=None, pf=None):
    n = len(slots); R1 = np.asarray(R1, float); k = 40.0 * 8e8
    t = dict(slot=np.asarray(slots, np.int64), R1=R1, R2=k / R1, R3=np.full(n, 1e6) if R3 is None else np.asarray(R3, float),
             agent=np.zeros(n, bool) if agent is None else np.asarray(agent, bool), complete_slot=cs)
    return en.Coin(t, pool, lambda E: 0, pf, False)
H = en.blocks(en.HOLD)
cfg = en.Cfg(zero, exec_blocks=2, failures=False)
# 1 zero-move round trip on the curve (dead token): every exit returns stake minus two fee sides and two attempts
c = coin([1000, 1001], [40, 40]); o = en.run_position(c, 0, 1, cfg, np.array([100.0]))
want = en.S * (1 - en.FEE) * 1 - en.STAKE; ok = all(abs(o[x]['net'] - (en.S * (1 - en.FEE) - en.STAKE - 2 * en.ATT)) < 1e-9 for x in o)
check('zero-move round trip, all exits', ok, str({x: round(o[x]['net'], 6) for x in o}))
# 2 entry executes after signal + delay + exec blocks
ok_, T, Ee, v0, ce, ae = en.enter(c, np.random.default_rng(0), cfg, 0); check('entry block = signal + 2', Ee == 1002, str(Ee))
# 3 information delay pushes detection and execution later
c = coin(list(range(1000, 1040)), [40] * 20 + [40 * 1.2] * 20, agent=[False] * 20 + [True] * 20)
d0, _ = en.detect_feed(c, np.random.default_rng(0), cfg, 1005, 1100, en.rally_rule)
cfg5 = en.Cfg(lambda rng, n: np.full(n, 5.0), failures=False)
d5, _ = en.detect_feed(c, np.random.default_rng(0), cfg5, 1005, 1100, en.rally_rule)
check('rally detected at its block with zero delay', d0 is not None and abs(d0 - 1020) < 1e-9, str(d0))
check('5 s delay detects 5 s later', d5 is not None and abs(d5 - (1020 + 5 / en.SLOT_S)) < 1e-6, str(d5))
# 4 participant-made rise is not an agent rally
c2 = coin(list(range(1000, 1040)), [40] * 20 + [40 * 1.2] * 20)
d, _ = en.detect_feed(c2, np.random.default_rng(0), cfg, 1005, 1100, en.rally_rule); check('participant rise not detected', d is None)
# 5 out-of-order feed: rule uses only received blocks (a block delayed beyond the window end is never seen)
def late_last(rng, n): x = np.zeros(n); x[np.arange(n) == 20] = 1e6; return x
cl = en.Cfg(late_last, failures=False)
d, _ = en.detect_feed(c, np.random.default_rng(0), cl, 1005, 1100, en.rally_rule)
check('delayed block not used before it arrives', d is None or d > 1020, str(d))
# 6 deterministic liquidity failure: quote above real SOL fails and retries until terminal
c3 = coin([1000, 1001, 1002], [40, 40, 40], R3=[0.0, 0.0, 0.0]); r = en.liquidate(c3, np.random.default_rng(0), cfg, 1e7, 1001, 1001 + H)
check('unpayable quote -> terminal unsold after retry limit', r[2] == 'terminal_unsold' and r[4] == en.MAX_EXIT_ATTEMPTS and r[0] == 0.0, str(r))
capcfg = en.Cfg(zero, liquidity='capped', failures=False); r = en.liquidate(c3, np.random.default_rng(0), capcfg, 1e7, 1001, 1001 + H)
check('capped bound pays at most real SOL + own SOL', r[2] == 'curve' and abs(r[0] - (0.0 + en.S) * (1 - en.FEE)) < 1e-9, str(r))
# 7 stochastic failure always -> terminal; costs counted per attempt
pf = {(s_, False, 0): 1.0 for s_ in ('buy', 'sell')}; c4 = coin([1000, 1001], [40, 40], pf=pf)
cf = en.Cfg(zero, failures=True); ok_, *_ = en.enter(c4, np.random.default_rng(0), cf, 0)
check('entry fails after 3 attempts when failure prob = 1', ok_ is False)
# 8 pool liquidation after completion uses the state before the first pool trade after E, never earlier
pool = dict(slot=np.array([1005, 1010]), coin=np.array([1e9, 2e9]), quote=np.array([1e9, 1e9]))
c5 = coin([1000, 1001, 1004], [40, 40, 40], cs=1004, pool=pool); r = en.liquidate(c5, np.random.default_rng(0), cfg, 1e6, 1004, 1004 + H)
want = 1e9 * 1e6 / (2e9 + 1e6) * (1 - en.POOL_FEE)
check('pool sale at first state after E', r[2] == 'pool' and abs(r[0] - want) < 1e-6 and r[3] == 1006, str(r))
c6 = coin([1000, 1001, 1004], [40, 40, 40], cs=1004, pool=dict(slot=np.array([1050]), coin=np.array([1e9]), quote=np.array([1e9])))
r = en.liquidate(c6, np.random.default_rng(0), cfg, 1e6, 1004, 1004 + H); check('waits until the pool trades', r[3] >= 1050, str(r[3]))
print('ALL ENGINE TESTS PASS' if not FAIL else f'{len(FAIL)} FAILED {FAIL}')
