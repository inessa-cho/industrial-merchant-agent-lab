"""Cargo allocation under cash, capacity, availability and position limits (one unit = one cargo slot)."""


def allocate(cands, cash, capacity_free, held=None, max_units=None, max_fraction=None, total_capacity=None, mode="greedy_absolute"):
    """Return [(cid, qty)].

    cands: [{"commodity", "price", "margin" (expected credits per unit), "rel" (relative margin), "available"}]
    mode: "top1" (best relative margin only), "greedy_relative", "greedy_absolute" (credits per cargo slot).
    max_units / max_fraction cap the position per commodity, including units already held.
    """
    held = held or {}
    key = (lambda c: (-c["rel"], c["commodity"])) if mode in ("top1", "greedy_relative") else (lambda c: (-c["margin"], c["commodity"]))
    order = sorted((c for c in cands if c["margin"] > 0 and c["available"] > 0), key=key)
    if mode == "top1":
        order = order[:1]
    out = []
    for c in order:
        if capacity_free <= 0 or cash < c["price"]:
            continue
        cap = capacity_free
        limit = None
        if max_units is not None:
            limit = max_units
        if max_fraction is not None and total_capacity:
            lf = int(max_fraction * total_capacity)
            limit = lf if limit is None else min(limit, lf)
        if limit is not None:
            cap = min(cap, max(0, limit - held.get(c["commodity"], 0)))
        q = int(min(cap, c["available"], cash // c["price"]))
        if q > 0:
            out.append((c["commodity"], q))
            cash -= q * c["price"]
            capacity_free -= q
    return out
