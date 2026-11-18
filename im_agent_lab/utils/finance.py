"""Financial heuristics computed from public rules and the agent's own state (no engine formulas)."""


def spendable(cash, reserve_fraction, start_cash):
    """Cash available for trading after keeping a reserve proportional to starting cash."""
    return max(0.0, cash - reserve_fraction * start_cash)


def insurance_worth_it(rules, risk_aversion):
    """Insure if the risk-weighted expected compensation per move beats the premium (both scale with cargo cost)."""
    ins = rules["insurance"]
    expected_cover = ins["accident_probability_per_move"] * ins["loss_rate"] * ins["compensation_rate"]
    return risk_aversion * expected_cover >= ins["premium_rate"] > 0 or (ins["premium_rate"] == 0 and expected_cover > 0)


def upgrade_choice(rules, obs, margin_per_unit, days_left, trips_per_day, payback, reserve):
    """Next ship tier worth buying now, or None.

    Expected benefit = extra capacity x estimated margin per unit x remaining trips; the cost is the published
    upgrade cost minus the current ship value shown in the observation (the credit rule is in the public rules).
    """
    tiers = rules["ship"]["tiers"]
    cur = obs["player"]["ship"]["tier"]
    if cur >= len(tiers) or margin_per_unit <= 0:
        return None
    nxt = tiers[cur]                              # tiers are 1-based in the rules list order
    cost = max(0.0, nxt["upgrade_cost"] - obs["player"]["ship"]["value"])
    if cost > obs["player"]["cash"] - reserve:
        return None
    gain = (nxt["capacity"] - obs["player"]["capacity"]) * margin_per_unit * max(0, days_left) * trips_per_day
    return nxt["tier"] if gain >= payback * cost else None


def loan_amount(obs, fraction):
    """Credits to borrow now (multiple of 0.1) to reach ``fraction`` of the public loan limit."""
    head = obs["player"]["loan_headroom"]
    want = round(head * fraction, 1)
    return want if want >= 1 else 0


def repayment(obs, keep_cash):
    debt = obs["player"]["debt"]["total"]
    pay = min(debt, obs["player"]["cash"] - keep_cash)
    return round(pay, 1) if pay >= 0.1 else 0
