#!/usr/bin/env python3
"""Tests for the v3 recorder decoding (offline). Run: python3 recorder/tests_v3.py"""
import base64, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import events as E, pump_recorder as R   # noqa: E402

FIX = json.load(open(os.path.join(HERE, "fixtures", "log_samples.json")))
ok = True


def check(name, cond):
    global ok
    print(("PASS  " if cond else "FAIL  ") + name); ok &= bool(cond)


rows = [r for m in FIX for r in R.tx_rows(m["params"]["result"]["context"]["slot"], m["params"]["result"]["value"]["signature"],
                                         m["params"]["result"]["value"].get("err"), m["params"]["result"]["value"]["logs"], 0)]
kinds = {r["k"] for r in rows}
check("fixture yields curve, PumpSwap and failed rows", {"c", "a", "fail"} <= kinds)
c = [r for r in rows if r["k"] == "c"]
check("curve trades carry quote mint and integer amounts", all("qmint" in r and isinstance(r["sol"], int) for r in c))
a = [r for r in rows if r["k"] == "a"]
check("PumpSwap trades carry pool, user, quote and base", all(r["pool"] and r["user"] and r["quote"] >= 0 for r in a))
check("failed rows carry the error and no trade fields", all("err" in r and "mint" not in r for r in rows if r["k"] == "fail"))

# an event emitted by another program must be ignored, even with a valid pump.fun discriminator
data = next(l for m in FIX if m["params"]["result"]["value"].get("err") is None
            for l in m["params"]["result"]["value"]["logs"]
            if l.startswith("Program data: ") and E.decode(base64.b64decode(l[14:])) is not None)
fake = ["Program Fake1111111111111111111111111111111111 invoke [1]", data,
        "Program Fake1111111111111111111111111111111111 success"]
check("look-alike event from another program ignored", R.tx_rows(1, "sig", None, fake, 0) == [])
real = [f"Program {E.PUMP} invoke [1]", data, f"Program {E.PUMP} success"]
check("same bytes from pump.fun decoded", len(R.tx_rows(1, "sig", None, real, 0)) == 1 or
      len(R.tx_rows(1, "sig", None, [f"Program {E.AMM} invoke [1]", data, f"Program {E.AMM} success"], 0)) == 1)
check("truncated logs marked for backfill", any(r["k"] == "trunc" for r in R.tx_rows(1, "s", None, ["Log truncated"], 0)))

# older, shorter event versions decode up to the last field present
full = base64.b64decode(data[14:])
check("shortened event still decodes its leading fields", E.raw(full[:120]) is not None)
check("unknown discriminator returns None", E.decode(b"\x00" * 40) is None)
print("all passed" if ok else "FAILURES"); sys.exit(0 if ok else 1)
