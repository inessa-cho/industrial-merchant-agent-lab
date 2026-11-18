"""Dated market memory built only from the agent's own observations of the current country.

Remote prices are never queried. An estimate for another country is the last price the agent itself saw
there, with an age-based confidence ``0.5 ** (age / half_life)``. Which markets exist and when they open
comes from the public rules (``public_info()["registered_markets"]``).
"""


class MarketMemory:
    def __init__(self, public):
        self.registered = {}            # cid -> {country: available_from_tier}
        self.country_tier = {c["id"]: c["unlock_tier"] for c in public["countries"]}
        for m in public["registered_markets"]:
            self.registered.setdefault(m["commodity"], {})[m["country"]] = max(m["available_from_tier"], self.country_tier[m["country"]])
        self.last = {}                  # (country, cid) -> (day, price, available)
        self.history = {}               # (country, cid) -> [(day, price)]

    def update(self, obs):
        day, here = obs["day"], obs["country"]
        for m in obs["market"]:
            key = (here, m["commodity"])
            self.last[key] = (day, m["price"], m["available"])
            h = self.history.setdefault(key, [])
            if h and h[-1][0] == day:
                h[-1] = (day, m["price"])
            else:
                h.append((day, m["price"]))

    def open_countries(self, cid, tier):
        return [c for c, t in self.registered.get(cid, {}).items() if t <= tier]

    def estimate(self, country, cid, day, half_life):
        """(price, confidence, age) from own dated observations, or None if never observed."""
        rec = self.last.get((country, cid))
        if not rec:
            return None
        age = day - rec[0]
        return rec[1], 0.5 ** (age / half_life) if half_life > 0 else (1.0 if age == 0 else 0.0), age

    def best_sale(self, cid, here, day, tier, half_life, min_conf, local_price=None):
        """Best confidence-weighted price elsewhere: (country, effective_price, raw_price, confidence)."""
        best = None
        for c in self.open_countries(cid, tier):
            if c == here:
                continue
            est = self.estimate(c, cid, day, half_life)
            if not est or est[1] < min_conf:
                continue
            price, conf, _ = est
            ref = local_price if local_price is not None else price
            eff = conf * price + (1 - conf) * ref          # shrink stale estimates toward the local price
            if best is None or eff > best[1]:
                best = (c, eff, price, conf)
        return best

    def mean_known_price(self, cid, day, tier, half_life):
        """Mean of the latest own observations across open markets (a public-information proxy for Day 60 valuation)."""
        vals = [self.last[(c, cid)][1] for c in self.open_countries(cid, tier) if (c, cid) in self.last]
        return sum(vals) / len(vals) if vals else None

    def trend(self, country, cid, lookback):
        """Relative change per day over the last ``lookback`` own observations of this market (None if too few)."""
        h = self.history.get((country, cid), [])[-lookback:]
        if len(h) < 2 or h[-1][0] == h[0][0]:
            return None
        return (h[-1][1] / h[0][1] - 1) / (h[-1][0] - h[0][0])

    def staleness(self, country, day):
        days = [d for (c, _), (d, _, _) in self.last.items() if c == country]
        return day - max(days) if days else None
