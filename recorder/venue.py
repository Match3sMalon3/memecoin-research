"""Preserve additional venue fields without changing the frozen v3 identity or IDLs."""
import events as E


def event(data, anomalies=None):
    row = E.decode(data)
    if row is not None and row["k"] not in ("c", "a", "new", "pool"):
        return row
    parsed = E.raw(data)
    if parsed is None:
        if anomalies is not None:
            anomalies["unknown_discriminator"] += 1
        return None
    name, fields = parsed
    if row is None:
        if name == "PostCompleteBuyEvent":
            return dict(k="post", **fields)
        if anomalies is not None and name in ("TradeEvent", "BuyEvent", "SellEvent",
                                               "CreateEvent", "CompletePumpAmmMigrationEvent",
                                               "CreatePoolEvent"):
            anomalies["short_" + name] += 1
        return None
    # The SOL fields can be zero for non-SOL pairs. Save the actual quote quantities.
    # Missing values remain absent. Zero is a measurement, never a substitute for missing.
    extra = {
        "c": ("quote_amount", "virtual_quote_reserves", "real_quote_reserves",
              "quote_transfer_fee", "block0_fee", "mayhem_mode"),
        "a": ("virtual_quote_reserves", "quote_amount_in", "quote_amount_out"),
        "new": ("quote_mint", "virtual_quote_reserves", "is_mayhem_mode", "is_holder_reward"),
        "pool": ("base_mint_decimals", "quote_mint_decimals", "is_holder_reward"),
    }[row["k"]]
    if row["k"] in ("a", "c"):
        extra += ("cashback", "holder_rewards", "creator_fee_unclaimed", "buyback_fee", "ix_name")
    for key in extra:
        if key in fields:
            row[key] = fields[key]
    return row
