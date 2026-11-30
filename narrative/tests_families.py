"""Deterministic tests + synthetic examples for narrative/families.py. Run: python3 -m narrative.tests_families"""
import random
from narrative.families import Launch, Evidence, track, norm_key


def L(i, ts, name, sym, mint=None):
    return Launch(ts=ts, slot=1000 + i, idx=0, mint=mint or f"M{i}", name=name, symbol=sym)


def by_mint(rows):
    return {r["mint"]: r for r in rows}


def t01_normalise():
    assert norm_key("$GOAT") == "goat"
    assert norm_key("Dacity Coin") == "dacity"
    assert norm_key("dacitycoin") == "dacity"
    assert norm_key("Pokémon ") == "pokemon"
    assert norm_key("The Official TRUMP") == "trump"
    assert norm_key(None) == "" and norm_key(float("nan")) == ""


def t02_basic_family_and_rank():
    rows = by_mint(track([L(1, 100, "Peanut the Squirrel", "PNUT"), L(2, 160, "Peanut", "PNUT"),
                          L(3, 170, "pnut on sol", "$PNUT"), L(4, 200, "Moo Deng", "MOODENG")]))
    assert rows["M1"]["rank_in_family"] == 1 and rows["M2"]["family_id"] == rows["M1"]["family_id"]
    assert rows["M3"]["rank_in_family"] == 3 and rows["M3"]["secs_since_family_first"] == 70
    assert rows["M4"]["family_id"] != rows["M1"]["family_id"]
    assert rows["M3"]["family_n_prior_300s"] == 2


def t03_containment_one_directional():
    rows = by_mint(track([L(1, 100, "dacity", "DACITY"), L(2, 110, "audacity", "AUDACITY")]))
    assert rows["M2"]["family_id"] == rows["M1"]["family_id"]          # later contains earlier
    rows = by_mint(track([L(1, 100, "audacity", "AUDACITY"), L(2, 110, "dacity", "DACITY")]))
    assert rows["M2"]["family_id"] != rows["M1"]["family_id"]          # documented limitation


def t04_degenerate_unassignable():
    rows = by_mint(track([L(1, 100, "test", "TEST"), L(2, 101, "1", "1"), L(3, 102, "@", "@")]))
    assert all(r["family_id"] is None for r in rows.values())


def t05_prefix_invariance():
    rng = random.Random(7)
    vocab = ["peanut", "moodeng", "dacity", "audacity", "trillions", "ukon", "japaneseape", "hood", "teddy"]
    launches = [L(i, 100 + i * rng.randint(1, 9), rng.choice(vocab) + rng.choice(["", " coin", " 2.0"]),
                  rng.choice(vocab).upper()) for i in range(300)]
    ev = [Evidence(ts=90 + 7 * i, source="synthetic", text=f"everyone says {rng.choice(vocab)}") for i in range(200)]
    full = track(launches, ev)
    for cut in (1, 37, 150, 299):
        part = track(launches[:cut], ev)
        assert part == full[:cut], cut


def t06_order_independence():
    launches = [L(i, 100 + 3 * i, n, n.upper()) for i, n in enumerate(["ukon", "ukon", "kirk", "kirkcoin", "ukon"])]
    a = track(launches)
    b = track(list(reversed(launches)))
    assert a == b


def t07_no_lookahead_evidence():
    # TRILLIONS example (guide p.35): repeated word in coverage precedes the coin.
    ev = [Evidence(100, "news", "Plasma: trillions in stablecoin volume"),
          Evidence(150, "x", "trillions of transactions"),
          Evidence(500, "x", "TRILLIONS coin just launched")]          # after the launch: must not count
    rows = by_mint(track([L(1, 300, "TRILLIONS", "TRILLIONS")], ev))
    r = rows["M1"]
    assert r["evidence_first_ts"] == 100 and r["evidence_lead_s"] == 200 and r["evidence_n_prior"] == 2
    # same-second evidence is excluded (strictly before)
    rows = by_mint(track([L(1, 100, "TRILLIONS", "TRILLIONS")], ev))
    assert rows["M1"]["evidence_first_ts"] is None


def t08_never_merge_never_relabel():
    # family A 'apple', family B 'banana'; a bridge 'applebanana' joins earliest, records the other
    rows = track([L(1, 100, "apple", "APPLE"), L(2, 110, "banana", "BANANA"), L(3, 120, "applebanana", "APBA"),
                  L(4, 130, "banana", "BANANA")])
    m = by_mint(rows)
    assert m["M3"]["family_id"] == m["M1"]["family_id"] and m["M3"]["also_matches"] == str(m["M2"]["family_id"])
    assert m["M4"]["family_id"] == m["M2"]["family_id"]                 # B not merged into A


def t09_alias_respects_time():
    # Japanese ape (guide p.33): first coin named by description, real name 'ukon' learned at ts=400.
    launches = [L(1, 100, "Japanese Ape", "JP"), L(2, 300, "Ukon", "UKON"), L(3, 500, "ukon", "UKON2")]
    aliases = {"ukon": ("japaneseape", 400)}
    m = by_mint(track(launches, aliases=aliases))
    assert m["M2"]["family_id"] != m["M1"]["family_id"]                 # alias not yet known at 300
    assert m["M3"]["family_id"] == m["M1"]["family_id"]                 # known at 500
    assert m["M3"]["also_matches"] == str(m["M2"]["family_id"])


def t10_windows_count_only_past():
    launches = [L(i, 100 + i * 200, "hood", "HOOD") for i in range(6)]  # every 200 s
    m = by_mint(track(launches))
    assert m["M5"]["family_n_prior_300s"] == 1 and m["M5"]["family_n_prior_3600s"] == 5
    assert m["M0"]["family_n_prior_300s"] == 0


def t11_no_chain_drift_by_default():
    seq = [L(1, 100, "monkey", "MONKEY"), L(2, 110, "space monkey", "SPMK"), L(3, 120, "spacex", "SPMK")]
    m = by_mint(track(seq))
    assert m["M2"]["family_id"] == m["M1"]["family_id"]
    assert m["M3"]["family_id"] != m["M1"]["family_id"]                 # 'spmk' not inherited
    m = by_mint(track(seq, grow_keys=True))
    assert m["M3"]["family_id"] == m["M1"]["family_id"]                 # v0 drift reproduced


TESTS = [v for k, v in sorted(globals().items()) if k.startswith("t") and k[1:3].isdigit()]

if __name__ == "__main__":
    for t in TESTS:
        t()
        print("PASS", t.__name__)
    print(f"{len(TESTS)}/{len(TESTS)} passed")
