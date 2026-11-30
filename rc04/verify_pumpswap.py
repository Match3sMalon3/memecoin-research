"""D15 canonical verification: decode PumpSwap SellEvents from canonical blocks for a sample of the dataset's
migration-pool sells; check reserve semantics (r1, r2 + r3), the output formula and the fees actually charged."""
import hashlib, json, struct, sys, os
import duckdb, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'recorder'))
from backfill_blocks import call, b58dec, B58
AMM = 'pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA'; CPI = bytes.fromhex('e445a52e51cb9a1d')
SE = hashlib.sha256(b'event:SellEvent').digest()[:8]
F = [('timestamp', 'q'), ('base_amount_in', 'Q'), ('min_quote_amount_out', 'Q'), ('user_base_token_reserves', 'Q'), ('user_quote_token_reserves', 'Q'),
     ('pool_base_token_reserves', 'Q'), ('pool_quote_token_reserves', 'Q'), ('quote_amount_out', 'Q'), ('lp_fee_basis_points', 'Q'), ('lp_fee', 'Q'),
     ('protocol_fee_basis_points', 'Q'), ('protocol_fee', 'Q'), ('quote_amount_out_without_lp_fee', 'Q'), ('user_quote_amount_out', 'Q'),
     ('pool', 'K'), ('user', 'K'), ('ubta', 'K'), ('uqta', 'K'), ('pfr', 'K'), ('pfrta', 'K'), ('coin_creator', 'K'),
     ('coin_creator_fee_basis_points', 'Q'), ('coin_creator_fee', 'Q'), ('cashback_fee_basis_points', 'Q'), ('cashback', 'Q'),
     ('buyback_fee_basis_points', 'Q'), ('buyback_fee', 'Q'), ('virtual_quote_reserves', 'X')]
def b58enc(b):
    n = int.from_bytes(b, 'big'); s = ''
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return '1' * (len(b) - len(b.lstrip(b'\0'))) + s
def decode(d):
    o = 8; out = {}
    for name, t in F:
        if t == 'K': out[name] = b58enc(d[o:o + 32]); o += 32
        elif t == 'X': out[name] = int.from_bytes(d[o:o + 16], 'little', signed=True); o += 16
        else: out[name] = struct.unpack_from('<' + t, d, o)[0]; o += 8
    return out
c = duckdb.connect()
S = c.sql("""select * from (select slot, idx, seq, mint, pool, token_amount, sol_lamports, r1, r2, r3 from '/home/claude/upstream_r3/up*.parquet'
   where venue='pumpswap' and not failed and migration_pool and side='sell') order by hash(slot * 7919 + idx) limit 16""").df()
res = []
for r in S.itertuples():
    st, blk = call('getBlock', [int(r.slot), {'encoding': 'json', 'transactionDetails': 'full', 'rewards': False,
                                               'maxSupportedTransactionVersion': 1, 'commitment': 'finalized'}])
    if st != 'ok': res.append(dict(slot=int(r.slot), status=st)); continue
    found = None
    for tx in blk['transactions']:
        m = tx['meta']
        if m is None or m.get('err') is not None: continue
        keys = tx['transaction']['message']['accountKeys'] + m.get('loadedAddresses', {}).get('writable', []) + m.get('loadedAddresses', {}).get('readonly', [])
        if AMM not in keys: continue
        pi = keys.index(AMM)
        for g in m.get('innerInstructions') or []:
            for ix in g['instructions']:
                if ix['programIdIndex'] != pi: continue
                d = b58dec(ix['data'])
                if d[:8] == CPI and d[8:16] == SE:
                    e = decode(d[8:])
                    if e['pool'] == r.pool and e['base_amount_in'] == int(r.token_amount): found = e
    if not found: res.append(dict(slot=int(r.slot), status='not found')); continue
    e = found
    q_virtual = e['pool_quote_token_reserves'] + e['virtual_quote_reserves']
    gross = q_virtual * e['base_amount_in'] // (e['pool_base_token_reserves'] + e['base_amount_in'])
    res.append(dict(slot=int(r.slot), status='ok',
        r1_eq_pool_base=float(r.r1) == float(e['pool_base_token_reserves']),
        r2_eq_pool_quote=float(r.r2) == float(e['pool_quote_token_reserves']),
        r3_eq_virtual_quote=(r.r3 is not None and float(r.r3) == float(e['virtual_quote_reserves'])),
        dataset_sol_eq_gross_out=int(r.sol_lamports) == e['quote_amount_out'] or int(r.sol_lamports) == e['quote_amount_out_without_lp_fee'],
        formula_gross_vs_event=(gross - e['quote_amount_out']) / max(e['quote_amount_out'], 1),
        lp_bps=e['lp_fee_basis_points'], protocol_bps=e['protocol_fee_basis_points'], creator_bps=e['coin_creator_fee_basis_points'],
        cashback_bps=e['cashback_fee_basis_points'], buyback_bps=e['buyback_fee_basis_points'],
        user_received_share=e['user_quote_amount_out'] / max(e['quote_amount_out'], 1)))
    print(json.dumps(res[-1]), flush=True)
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verify_pumpswap.json'), 'w'), indent=1)
