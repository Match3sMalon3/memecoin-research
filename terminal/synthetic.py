"""Deterministic synthetic world for the end-to-end demonstration. SYNTHETIC: never empirical evidence.
Narratives emerge in social posts; tokens copy them; each token has a curve whose demand follows its narrative's
attention with noise; a GMGN-like call-out feed posts theses about some tokens with multiplier snapshots."""
import numpy as np
from meme.evidence import Evidence, hash_author
from narrative.families import Launch

V0_SOL, V0_TOK = 30.0, 1.073e9
NARR = [("peanut squirrel", "PNUT", 1.0), ("moo deng hippo", "MOODENG", 0.6), ("quantum toaster", "TOAST", 0.0)]


def world(seed=7, T=6 * 3600, step=60):
    rng = np.random.default_rng(seed)
    posts, launches, curves, calls = [], [], {}, []
    start = 1_800_000_000
    for k, (topic, sym, strength) in enumerate(NARR):
        t_birth = start + 600 * k
        for t in range(t_birth, start + T, step):
            age = (t - t_birth) / 3600
            rate = strength * 6 * age * np.exp(-age) + 0.05             # attention rises then fades
            for j in range(rng.poisson(rate)):
                posts.append(Evidence(source="x", adapter="synthetic", kind="post", text=f"{topic} {rng.choice(['lol', 'wow', 'is everywhere', 'today'])}",
                                      observed_ts=t + int(rng.integers(0, step)), source_ts=t,
                                      author_key=hash_author(f"u{rng.integers(0, 400)}", "s"), community=f"c{rng.integers(0, 5)}"))
        n_tok = 1 + rng.poisson(6 * strength)
        for j in range(n_tok):
            lt = t_birth + 900 + int(rng.exponential(1800)) * (j > 0)
            mint = f"{sym}{j}"
            name = topic.title() if j == 0 or rng.random() < 0.5 else f"{topic.split()[0].title()} 2.0"
            launches.append(Launch(lt, lt, 0, mint, name, sym if rng.random() < 0.8 else sym + "X"))
            vs, vt, rs, path = V0_SOL, V0_TOK, 0.0, []
            for t in range(lt, start + T, step):
                age = (t - t_birth) / 3600
                demand = max(0.0, strength * 3 * age * np.exp(-age) / (1 + 0.5 * j) + rng.normal(0, 0.3))
                sold = max(0.0, rng.normal(0.4 * demand, 0.3)) if t - lt > 1200 else 0.0
                vs, vt, rs = vs + demand, vt * (vs / (vs + demand)) if demand else vt, rs + demand
                out = min(sold, rs * 0.5); vs, rs = vs - out, rs - out; vt = vt * (vs + out) / vs if out else vt
                path.append((t, vs, vt, rs))
            curves[mint] = path
            if strength > 0 and j == 0:
                calls.append(dict(ulid=f"call-{mint}", mint=mint, t=lt + 300, author="caller1",
                                  thesis="cto by legit team, holders clean, still early. exit if it dumps below 10k"))
    return dict(posts=sorted(posts, key=lambda e: e.observed_ts), launches=sorted(launches, key=lambda l: (l.slot, l.mint)),
                curves=curves, calls=calls, start=start, T=T)


def price_at(path, t):
    """curve state at the last step <= t (None before launch)."""
    s = None
    for row in path:
        if row[0] > t:
            break
        s = row
    return s
