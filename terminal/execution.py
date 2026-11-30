"""Paper execution on a constant-product bonding curve with the same cost assumptions as rc04/engine.py
(1.25% fee per side, 0.001 SOL per attempt, sells cannot pay out more than the curve's real SOL: they fail).
For historical October coins, use rc04.engine.run_position (block-level, with measured latency and failures)."""
from rc04.engine import FEE, ATT


def buy(v_sol, v_tok, real_sol, sol_in):
    s = sol_in * (1 - FEE)
    tok = v_tok - v_sol * v_tok / (v_sol + s)
    return tok, (v_sol + s, v_tok - tok, real_sol + s), sol_in + ATT


def sell(v_sol, v_tok, real_sol, tok_in):
    out = v_sol - v_sol * v_tok / (v_tok + tok_in)
    if out > real_sol:
        return None                              # liquidity fail (D16 rule): no partial fill
    return out * (1 - FEE) - ATT
