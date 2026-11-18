"""Configurable planning trader: the shared core of most strategies.

Each visit (day, country, moves left) runs four phases, one action per decision:
  1. sell   - sell holdings whose local price beats the agent's target
  2. manage - insurance, loans and repayment, ship upgrades, house/car (lifestyle)
  3. buy    - buy goods expected to sell higher elsewhere (dated own observations, news, trends)
  4. move   - travel to the best destination (greedy or 3-move route plan), explore, or end the day
Strategies differ only in configuration (see agents/portfolio.py). Everything comes from the public turn.
"""
from itertools import product

from ..base import Agent
from ..utils.cargo import allocate
from ..utils.finance import insurance_worth_it, loan_amount, repayment, spendable, upgrade_choice
from ..utils.market import MarketMemory
from ..utils.news import NewsReader

BASE_CONFIG = {
    "half_life_days": 3.0,          # staleness of own remote observations
    "min_confidence": 0.15,
    "min_margin": 0.05,             # required relative margin to buy
    "min_sell_margin": 0.02,        # sell when price >= avg x (1 + this) ...
    "sell_tolerance": 0.03,         # ... and within this of the best known price elsewhere
    "stop_loss": 0.10,
    "max_hold_days": 6,
    "allocation": "greedy_relative",  # top1 | greedy_relative | greedy_absolute
    "max_position_units": None,
    "max_position_fraction": None,
    "reserve_fraction": 0.0,        # of starting cash kept back from trading
    "use_news": 0.0,                # weight of news-text signals
    "use_trend": 0.0,               # weight of own observed trends
    "trend_lookback": 4,
    "trend_mode": "momentum",       # momentum | mean_reversion
    "use_loans": False,
    "loan_fraction": 0.0,
    "loan_until_day": 45,
    "repay_from_day": 57,
    "insurance_risk_aversion": 0.0,  # 0 = never insure; >0 compares risk-weighted cover with the premium
    "upgrade_policy": "never",      # never | benefit | eager
    "upgrade_payback": 1.5,
    "upgrade_reserve_fraction": 0.2,
    "upgrade_not_before_day": 1,    # earliest day on which a ship upgrade may be bought (1 = no delay)
    "upgrade_max_tier": 4,          # highest ship tier the agent may upgrade to (4 = no cap)
    "route": "greedy",              # greedy | plan3
    "explore": True,
    "explore_age_days": 4,
    "explore_bonus_fraction": 0.01,  # of max(starting cash, current cash): value of refreshing a stale country
    "next_day_discount": 0.5,       # margin multiplier when the goods cannot move today
    "lifestyle": False,
    "house_cash_multiple": 3.0,
    "car_cash_multiple": 4.0,
    "lifestyle_from_day": 20,
    "day60_policy": "sell_if_above_mean",   # sell_if_above_mean | hold | sell_all
    "day60_buy_below_mean": 0.0,    # >0: on Day 60 buy goods priced this far below the known mean (OP-EVAL-04 probe)
}


UPGRADE_POLICIES = ("never", "benefit", "eager")
LAST_UPGRADE_DAY = 54     # upgrades are considered only on days < 55 (see _manage)
SHIP_TIERS = 4            # GAME_SPEC: four ship tiers (structural)


def validate_upgrade_config(c):
    """Reject invalid or ineffective ship-upgrade settings (raises ValueError; called at construction)."""
    is_int = lambda v: isinstance(v, int) and not isinstance(v, bool)
    pol, day, tier = c["upgrade_policy"], c["upgrade_not_before_day"], c["upgrade_max_tier"]
    if pol not in UPGRADE_POLICIES:
        raise ValueError(f"upgrade_policy must be one of {UPGRADE_POLICIES}, got {pol!r}")
    if not is_int(day) or not 1 <= day <= 60:
        raise ValueError(f"upgrade_not_before_day must be an integer 1..60, got {day!r}")
    if not is_int(tier) or not 1 <= tier <= SHIP_TIERS:
        raise ValueError(f"upgrade_max_tier must be an integer 1..{SHIP_TIERS}, got {tier!r}")
    if pol == "never" and (day != 1 or tier != SHIP_TIERS):
        raise ValueError("upgrade_not_before_day / upgrade_max_tier have no effect with upgrade_policy 'never'")
    if pol != "never" and tier == 1:
        raise ValueError("upgrade_max_tier 1 forbids every upgrade; use upgrade_policy 'never'")
    if pol != "never" and day > LAST_UPGRADE_DAY:
        raise ValueError(f"upgrade_not_before_day {day} is after the last upgrade day {LAST_UPGRADE_DAY}; use upgrade_policy 'never'")


class PlannerAgent(Agent):
    name = "planner"
    default_config = BASE_CONFIG

    def __init__(self, config=None, seed=0):
        super().__init__(config=config, seed=seed)
        validate_upgrade_config(self.config)

    def on_reset(self):
        self.mem = None
        self.reader = None
        self.vkey = None
        self.phase = 0
        self.queue = []
        self.failed = set()
        self.signals_day, self.signals = None, {}
        self.held_since = {}
        self.realized = [0.0, 0]          # realized profit, units sold (own results)
        self.route = None                 # plan3: route chosen for this visit (buys target its stops)
        self.last_obs = None

    # ------------------------------------------------------------------ helpers
    def _init(self, turn):
        self.mem = MarketMemory(turn.public)
        self.reader = NewsReader(turn.public)
        self.start_cash = turn.rules["start"]["cash"]

    def _signals(self, obs):
        if self.signals_day != obs["day"]:
            self.signals_day = obs["day"]
            self.signals = self.reader.analyze(obs["news"]) if self.config["use_news"] else {}
        return self.signals

    def _sig(self, cid):
        s = self.signals.get(cid)
        return s["score"] * s["confidence"] if s else 0.0

    def _trend(self, here, cid):
        if not self.config["use_trend"]:
            return 0.0
        t = self.mem.trend(here, cid, self.config["trend_lookback"])
        if t is None:
            return 0.0
        return t if self.config["trend_mode"] == "momentum" else -t

    def _key(self, a):
        return tuple(sorted((k, str(v)) for k, v in a.items()))

    # ------------------------------------------------------------------ decision
    def decide(self, turn):
        obs = turn.obs
        if self.mem is None:
            self._init(turn)
        self.mem.update(obs)
        self.rules = turn.rules
        self._signals(obs)
        self.last_obs = obs
        vkey = (obs["day"], obs["country"], obs["moves_left"])
        if vkey != self.vkey:
            self.vkey, self.phase, self.queue, self.failed = vkey, 0, [], set()
        for _ in range(8):
            while self.queue:
                a = self.queue.pop(0)
                if self._key(a) not in self.failed:
                    return a
            if self.phase == 0:
                self.queue = self._sells(obs)
            elif self.phase == 1:
                self.queue = self._manage(obs, turn.rules)
            elif self.phase == 2:
                self.route = None
                if self.config["route"] == "plan3" and obs["moves_left"] > 0:
                    self.route = self._plan_route(obs, [d for d in obs["active_countries"] if d != obs["country"]], full=True)
                self.queue = self._buys(obs)
            elif self.phase == 3:
                ins = obs["player"]["insurance"]
                if ins["active"] and ins["premium_next_move"] > obs["player"]["cash"] and \
                        self._key({"type": "set_insurance", "active": False}) not in self.failed:
                    self.failed.add(self._key({"type": "set_insurance", "active": False}))
                    return {"type": "set_insurance", "active": False}     # cannot pay the premium: travel uninsured
                dest = self._destination(obs)
                self.phase = 4
                return {"type": "travel", "country": dest} if dest else None
            else:
                return None
            self.phase += 1
        return None

    def on_result(self, action, result):
        if not result["ok"]:
            self.failed.add(self._key(action))
            return
        t = action["type"]
        if t == "buy":
            self.held_since.setdefault(action["commodity"], self.vkey[0])
        elif t == "sell" and self.last_obs:
            held = self.last_obs["player"]["cargo"].get(action["commodity"])
            if held:
                self.realized[0] += (result["details"]["price"] - held["avg_purchase_price"]) * action["quantity"]
                self.realized[1] += action["quantity"]
                if held["quantity"] == action["quantity"]:
                    self.held_since.pop(action["commodity"], None)

    # ------------------------------------------------------------------ phases
    def _sells(self, obs):
        c, out = self.config, []
        day, here, tier = obs["day"], obs["country"], obs["tier"]
        cargo = obs["player"]["cargo"]
        for m in obs["market"]:
            cid = m["commodity"]
            if cid not in cargo:
                continue
            p, a, q = m["price"], cargo[cid]["avg_purchase_price"], cargo[cid]["quantity"]
            if day == 60:
                mean = self.mem.mean_known_price(cid, day, tier, c["half_life_days"])
                pol = c["day60_policy"]
                if pol == "sell_all" or (pol == "sell_if_above_mean" and mean is not None and p > mean):
                    out.append({"type": "sell", "commodity": cid, "quantity": q})
                continue
            best = self.mem.best_sale(cid, here, day, tier, c["half_life_days"], c["min_confidence"], local_price=p)
            elsewhere = best[1] if best else p
            score = c["use_news"] * self._sig(cid) * 0.02 + c["use_trend"] * self._trend(here, cid)
            target = max(a * (1 + c["min_sell_margin"]), elsewhere * (1 - c["sell_tolerance"])) * (1 + max(0.0, score))
            held_days = day - self.held_since.get(cid, day)
            if p >= target or (score < -0.01 and p >= a * (1 - c["stop_loss"])) or \
                    (held_days > c["max_hold_days"] and p >= a * (1 - c["stop_loss"])):
                out.append({"type": "sell", "commodity": cid, "quantity": q})
        return out

    def _manage(self, obs, rules):
        c, out = self.config, []
        p, day = obs["player"], obs["day"]
        want_ins = c["insurance_risk_aversion"] > 0 and insurance_worth_it(rules, c["insurance_risk_aversion"])
        if want_ins != p["insurance"]["active"]:
            out.append({"type": "set_insurance", "active": want_ins})
        if c["use_loans"] and day <= c["loan_until_day"] and p["debt"]["total"] < c["loan_fraction"] * rules["bank"]["loan_limit"]:
            amt = loan_amount(obs, c["loan_fraction"])
            if amt:
                out.append({"type": "take_loan", "amount": amt})
        if p["debt"]["total"] > 0 and (day >= c["repay_from_day"] or not c["use_loans"]):
            amt = repayment(obs, 0.0 if day >= c["repay_from_day"] else c["reserve_fraction"] * self.start_cash)
            if amt:
                out.append({"type": "repay_loan", "amount": amt})
        if (c["upgrade_policy"] != "never" and c["upgrade_not_before_day"] <= day <= LAST_UPGRADE_DAY
                and p["ship"]["tier"] < c["upgrade_max_tier"]):
            reserve = c["upgrade_reserve_fraction"] * self.start_cash
            per_unit = self.realized[0] / self.realized[1] if self.realized[1] else 0.0
            if c["upgrade_policy"] == "eager":
                per_unit, payback = max(per_unit, 1e-9), 0.0
            else:
                payback = c["upgrade_payback"]
            t = upgrade_choice(rules, obs, per_unit, 60 - day, 1.0, payback, reserve)
            if t:
                out.append({"type": "upgrade_ship", "tier": t})
        if c["lifestyle"] and day >= c["lifestyle_from_day"]:
            if p["house"] is None:
                for h in sorted(rules["house"]["tiers"], key=lambda x: -x["price"]):
                    if p["cash"] >= c["house_cash_multiple"] * h["price"]:
                        out.append({"type": "buy_house", "tier": h["tier"]})
                        break
            if p["car"] is None:
                for car in sorted(rules["car"]["tiers"], key=lambda x: -x["price"]):
                    if p["cash"] >= c["car_cash_multiple"] * car["price"]:
                        out.append({"type": "buy_car", "tier": car["tier"]})
                        break
        return out

    def _buys(self, obs):
        c = self.config
        day, here, tier, p = obs["day"], obs["country"], obs["tier"], obs["player"]
        cands = []
        for m in obs["market"]:
            cid, price = m["commodity"], m["price"]
            if m["available"] <= 0:
                continue
            if day == 60:
                if c["day60_buy_below_mean"] > 0:
                    mean = self.mem.mean_known_price(cid, day, tier, c["half_life_days"])
                    if mean and price < mean * (1 - c["day60_buy_below_mean"]):
                        cands.append({"commodity": cid, "price": price, "margin": mean - price, "rel": mean / price - 1, "available": m["available"]})
                    continue
                if obs["moves_left"] == 0:
                    continue
            if self.route:
                expected = max(self._eff(d, cid, day, tier, c["half_life_days"], price) for d in self.route)
            else:
                best = self.mem.best_sale(cid, here, day, tier, c["half_life_days"], c["min_confidence"], local_price=price)
                expected = best[1] if best else price
            boost = c["use_news"] * self._sig(cid) * 0.02 + c["use_trend"] * self._trend(here, cid) * 2
            expected *= (1 + boost)
            margin = expected - price
            if obs["moves_left"] == 0:
                margin *= c["next_day_discount"]
            rel = margin / price
            if rel >= c["min_margin"]:
                cands.append({"commodity": cid, "price": price, "margin": margin, "rel": rel, "available": m["available"]})
        cash = spendable(p["cash"], c["reserve_fraction"], self.start_cash)
        if p["insurance"]["active"]:      # keep cash for the per-move premium on the enlarged cargo (public rule)
            cash = max(0.0, (cash - p["insurance"]["premium_next_move"]) / (1 + self.rules["insurance"]["premium_rate"]))
        held = {k: v["quantity"] for k, v in p["cargo"].items()}
        plan = allocate(cands, cash, p["capacity_free"], held, c["max_position_units"], c["max_position_fraction"], p["capacity"], c["allocation"])
        return [{"type": "buy", "commodity": cid, "quantity": q} for cid, q in plan]

    # ------------------------------------------------------------------ travel
    def _dest_value(self, obs, dest):
        c, day, tier = self.config, obs["day"], obs["tier"]
        v = 0.0
        for cid, h in obs["player"]["cargo"].items():
            est = self.mem.estimate(dest, cid, day, c["half_life_days"])
            if est and dest in self.mem.open_countries(cid, tier):
                eff = est[1] * est[0] + (1 - est[1]) * h["avg_purchase_price"]
                v += h["quantity"] * max(0.0, eff - h["avg_purchase_price"])
        return v

    def _explore_bonus(self, obs, dest):
        c = self.config
        if not c["explore"]:
            return 0.0
        age = self.mem.staleness(dest, obs["day"])
        if age is None or age >= c["explore_age_days"]:
            return c["explore_bonus_fraction"] * max(self.start_cash, obs["player"]["cash"]) * (2 if age is None else 1)
        return 0.0

    def _destination(self, obs):
        if obs["moves_left"] <= 0:
            return None
        dests = [d for d in obs["active_countries"] if d != obs["country"]]
        if not dests:
            return None
        if self.config["route"] == "plan3":
            return self.route[0] if self.route else (self._plan_route(obs, dests, full=True) or [None])[0]
        scored = sorted(((self._dest_value(obs, d) + self._explore_bonus(obs, d), d) for d in dests), key=lambda x: (-x[0], x[1]))
        return scored[0][1] if scored[0][0] > 0 else None

    def _plan_route(self, obs, dests, full=False):
        """Enumerate routes of up to the remaining moves and simulate each one in order: cargo (current holdings
        plus the best purchase here) is sold at the stop where it is worth most along the rest of the route; at
        each stop the agent may buy the good with the best confidence-weighted gain at a *later* stop. Goods sold
        at one stop are gone, so the value of a route depends on its order (unlike the greedy single-stop choice)."""
        c, day, tier, here = self.config, obs["day"], obs["tier"], obs["country"]
        hl, cap = c["half_life_days"], obs["player"]["capacity"]
        countries = obs["active_countries"]
        local = [m for m in obs["market"] if m["available"] > 0]
        start = {cid: [h["quantity"], h["avg_purchase_price"]] for cid, h in obs["player"]["cargo"].items()}
        free, cash = obs["player"]["capacity_free"], obs["player"]["cash"]
        # one lookup per (country, commodity): (price, confidence) of own observation if that market is open
        table = {}
        for d in countries:
            for cid in self.mem.registered:
                if d in self.mem.open_countries(cid, tier):
                    est = self.mem.estimate(d, cid, day, hl)
                    if est:
                        table[(d, cid)] = (est[0], est[1], self.mem.last[(d, cid)][2])

        def eff(d, cid, fallback):
            e = table.get((d, cid))
            return e[1] * e[0] + (1 - e[1]) * fallback if e else fallback
        bonus = {d: self._explore_bonus(obs, d) for d in countries}
        best_route, best_val = None, 0.0
        for n in range(1, obs["moves_left"] + 1):
            for route in product(countries, repeat=n):
                if route[0] == here or any(a == b for a, b in zip(route, route[1:])):
                    continue
                cargo = {k: list(v) for k, v in start.items()}
                best_buy = None                       # best purchase here for this route
                for m in local:
                    gain = max(eff(d, m["commodity"], m["price"]) for d in route) - m["price"]
                    q = int(min(m["available"], free, cash // m["price"]))
                    if gain > 0 and q > 0 and (best_buy is None or gain * q > best_buy[0]):
                        best_buy = (gain * q, m["commodity"], q, m["price"])
                if best_buy:
                    q0 = cargo.get(best_buy[1], [0, best_buy[3]])
                    cargo[best_buy[1]] = [q0[0] + best_buy[2], best_buy[3]]
                val = sum(bonus[d] for d in set(route)) * 0.5
                for k, stop in enumerate(route):
                    rest = route[k + 1:]
                    for cid in list(cargo):
                        q, cost = cargo[cid]
                        here_v = eff(stop, cid, cost)
                        later = max([eff(d, cid, cost) for d in rest] or [cost])
                        if here_v >= later and here_v > cost:
                            val += q * (here_v - cost)
                            del cargo[cid]
                    if rest:
                        room = cap - sum(v[0] for v in cargo.values())
                        pick = None
                        for cid in self.mem.registered:
                            est = table.get((stop, cid))
                            if not est or est[1] < c["min_confidence"]:
                                continue
                            g = (max(eff(d, cid, est[0]) for d in rest) - est[0]) * est[1]
                            if g > 0 and (pick is None or g > pick[0]):
                                pick = (g, cid, est[0], est[2])
                        if pick and room > 0:
                            q = int(min(room, pick[3] or 0))
                            if q > 0:
                                cargo[pick[1]] = [cargo.get(pick[1], [0])[0] + q, pick[2]]
                if val > best_val + 1e-9:
                    best_route, best_val = route, val
        return (best_route if full else best_route[0]) if best_route else None

    def _eff(self, dest, cid, day, tier, hl, fallback):
        if dest not in self.mem.open_countries(cid, tier):
            return fallback
        est = self.mem.estimate(dest, cid, day, hl)
        if not est:
            return fallback
        return est[1] * est[0] + (1 - est[1]) * fallback
