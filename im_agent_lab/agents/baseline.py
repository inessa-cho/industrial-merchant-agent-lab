"""Baseline agents: Passive, Random and Local Trader."""
from ..base import Agent
from ..utils.market import MarketMemory


class PassiveAgent(Agent):
    name = "passive"
    description = "Ends every day without acting: the non-trading baseline."
    default_config = {}

    def decide(self, turn):
        return None


class RandomTrader(Agent):
    """Approved roster: Random Trader. Random legal buys, sells, moves and asset actions; the baseline floor."""
    name = "random"
    description = "Seeded random choice among valid actions, with a per-day action budget."
    default_config = {"actions_per_day": 8, "end_day_probability": 0.1, "asset_actions": True}

    def on_reset(self):
        self.day, self.used = None, 0

    def decide(self, turn):
        obs = turn.obs
        if obs["day"] != self.day:
            self.day, self.used = obs["day"], 0
        if self.used >= self.config["actions_per_day"] or self.rng.random() < self.config["end_day_probability"]:
            return None
        opts = [a for a in turn.valid_actions() if a["type"] != "end_day"
                and (self.config["asset_actions"] or a["type"] in ("buy", "sell", "travel"))]
        if not opts:
            return None
        self.used += 1
        a = opts[self.rng.below(len(opts))]
        act = {k: v for k, v in a.items() if k in ("type", "commodity", "country", "tier", "active")}
        if "max_quantity" in a:
            act["quantity"] = 1 + self.rng.below(a["max_quantity"])
        if "max_amount" in a:
            act["amount"] = round(a["min_amount"] + self.rng.random() * (a["max_amount"] - a["min_amount"]), 1) or a["max_amount"]
        return act


class LocalTrader(Agent):
    """Inexperienced player: buys what looks cheap against its own local history, sells at a markup,
    and moves only every few days (to the next active country in order)."""
    name = "local"
    description = "Buy below own observed local average, sell above purchase price; rare travel."
    default_config = {"cheap_below_local_mean": 0.03, "sell_markup": 0.05, "travel_every_days": 4, "budget_fraction": 0.6,
                      "max_lines": 2}

    def on_reset(self):
        self.mem = None
        self.vkey, self.stage = None, 0
        self.pending = []

    def decide(self, turn):
        obs, c = turn.obs, self.config
        if self.mem is None:
            self.mem = MarketMemory(turn.public)
        self.mem.update(obs)
        vkey = (obs["day"], obs["country"], obs["moves_left"])
        if vkey != self.vkey:
            self.vkey, self.stage = vkey, 0
        cargo = obs["player"]["cargo"]
        if self.stage == 0:
            self.stage = 1
            for m in obs["market"]:
                h = cargo.get(m["commodity"])
                if h and m["price"] >= h["avg_purchase_price"] * (1 + c["sell_markup"]):
                    self.stage = 0
                    return {"type": "sell", "commodity": m["commodity"], "quantity": h["quantity"]}
        if self.stage == 1:
            self.stage = 2
            here = obs["country"]
            picks = []
            for m in obs["market"]:
                hist = self.mem.history.get((here, m["commodity"]), [])
                if len(hist) >= 3 and m["available"] > 0:
                    mean = sum(p for _, p in hist) / len(hist)
                    if m["price"] < mean * (1 - c["cheap_below_local_mean"]):
                        picks.append((m["price"] / mean, m["commodity"], m))
            picks.sort()
            self.pending = []
            budget = obs["player"]["cash"] * c["budget_fraction"]
            free = obs["player"]["capacity_free"]
            for _, cid, m in picks[: c["max_lines"]]:
                q = int(min(m["available"], free, budget // m["price"]))
                if q > 0:
                    self.pending.append({"type": "buy", "commodity": cid, "quantity": q})
                    budget -= q * m["price"]
                    free -= q
        if self.stage == 2 and self.pending:
            return self.pending.pop(0)
        if self.stage == 2:
            self.stage = 3
            if obs["moves_left"] == 3 and obs["day"] % c["travel_every_days"] == 0:
                act = obs["active_countries"]
                nxt = act[(act.index(obs["country"]) + 1) % len(act)]
                return {"type": "travel", "country": nxt}
        return None
