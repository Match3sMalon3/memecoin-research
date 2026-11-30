"""Small pre-declared sweep of the narrative simulator. SYNTHETIC ONLY. Output lab/sim_sweep.json."""
import json
from lab.sim import Params, experiment
S = range(60)
cases = {
 "baseline_decaying_attention": Params(),
 "stationary_attention": Params(stationary=True),
 "simultaneous_launch_no_herd": Params(alpha=0, n_initial=10, gamma=0, stationary=True, T=60),
 "simultaneous_launch_herd": Params(alpha=0, n_initial=10, gamma=3, stationary=True, T=60),
 "fast_decay": Params(b=0.90),
 "slow_decay": Params(b=0.995),
 "copy_on_success": Params(eta=0.05),
 "heavy_creation_low_herd (fragmentation)": Params(alpha=0.3, gamma=0.2),
 "late_canonical_beta0": Params(t_canon=20, beta=0),
 "late_canonical_beta3": Params(t_canon=20, beta=3),
 "late_canonical_beta6": Params(t_canon=20, beta=6),
 "snipers_dominant": Params(rho=0.8),
 "bundled_supply": Params(bundle=0.5, bundle_trigger=2.0),
 "second_shock_at_60": Params(second_shock_t=60, second_shock=20),
}
out = {k: experiment(p, S) for k, p in cases.items()}
for k, v in out.items():
    print(f"{k:42s} N={v['mean_N']:.1f} first={v['first_win']:.2f} null={v['null']:.3f} canon={v['canon_win']} hhi={v['hhi']:.2f}")
json.dump(dict(label="SYNTHETIC - not empirical evidence", seeds=len(S), results=out), open("lab/sim_sweep.json", "w"), indent=1)
