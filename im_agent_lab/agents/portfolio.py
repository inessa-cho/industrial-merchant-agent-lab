"""The strategy portfolio built on PlannerAgent. Each class is a named, versioned configuration.

Approved roster (EXPERIMENT_SPEC §1): Random, Arbitrage, News Reactive, Inventory Optimizer, Conservative,
Aggressive, Lifestyle, Route Optimizer. Phase 2 additions: Passive, Local, Trend, Growth, Diversified, Hybrid.
"""
from .planner import PlannerAgent, BASE_CONFIG


def _cfg(**kw):
    unknown = set(kw) - set(BASE_CONFIG)
    assert not unknown, unknown
    return {**BASE_CONFIG, **kw}


class ArbitrageTrader(PlannerAgent):
    name = "arbitrage"
    description = "Buys where the local price is below its own dated observations elsewhere; travels to sell; stale data discounted."
    default_config = _cfg(allocation="greedy_relative", min_margin=0.06)


class TrendTrader(PlannerAgent):
    name = "trend"
    description = "Follows its own observed price trends (momentum by default, or mean reversion), plus arbitrage."
    default_config = _cfg(use_trend=1.0, trend_lookback=4, trend_mode="momentum", min_margin=0.04)


class NewsReactiveTrader(PlannerAgent):
    name = "news"
    description = "Approved roster: News Reactive Trader. Generic text rules on visible headline/body bias buys and sells."
    default_config = _cfg(use_news=1.0, min_margin=0.03, half_life_days=4.0)


class InventoryOptimizer(PlannerAgent):
    name = "inventory_optimizer"
    description = "Approved roster. Fills cargo by expected credits per cargo slot across several goods under cash/capacity limits."
    default_config = _cfg(allocation="greedy_absolute", min_margin=0.04)


class RouteOptimizer(PlannerAgent):
    name = "route_optimizer"
    description = "Approved roster. Plans up to the day's 3 moves by enumerating routes over its own dated observations."
    default_config = _cfg(route="plan3", min_margin=0.05)


class GrowthTrader(PlannerAgent):
    name = "growth"
    description = "Reinvests profit into ship capacity as soon as an upgrade pays back; no loans."
    default_config = _cfg(upgrade_policy="benefit", upgrade_payback=1.0, upgrade_reserve_fraction=0.1)


class ConservativeTrader(PlannerAgent):
    name = "conservative"
    description = "Approved roster. Keeps a cash reserve, no loans, insures cargo (risk-averse), larger required margin, capped positions."
    default_config = _cfg(reserve_fraction=0.3, min_margin=0.08, insurance_risk_aversion=3.0, max_position_fraction=0.5,
                          stop_loss=0.05)


class AggressiveTrader(PlannerAgent):
    name = "aggressive"
    description = "Approved roster. Borrows to the limit early, concentrates on the best margin, full capacity, eager upgrades, repays late."
    default_config = _cfg(use_loans=True, loan_fraction=1.0, loan_until_day=45, repay_from_day=58, allocation="top1",
                          min_margin=0.02, upgrade_policy="eager", upgrade_reserve_fraction=0.6)  # keeps working capital after upgrading


class DiversifiedTrader(PlannerAgent):
    name = "diversified"
    description = "Spreads cargo over many goods with per-commodity position caps (configurable for OP-BAL-06 studies)."
    default_config = _cfg(allocation="greedy_relative", max_position_units=None, max_position_fraction=0.2, min_margin=0.04)


class LifestyleTrader(PlannerAgent):
    name = "lifestyle"
    description = "Approved roster. Trades like Arbitrage, then buys a house and a car once cash is well above their prices."
    default_config = _cfg(lifestyle=True, house_cash_multiple=2.0, car_cash_multiple=3.0, lifestyle_from_day=15)


class HybridTrader(PlannerAgent):
    name = "hybrid"
    description = "Experienced player: route planning + news + trends + benefit-tested upgrades + modest loans + risk-weighted insurance."
    default_config = _cfg(route="plan3", use_news=0.6, use_trend=0.5, upgrade_policy="benefit", upgrade_payback=1.2,
                          use_loans=True, loan_fraction=0.5, loan_until_day=40, repay_from_day=56, insurance_risk_aversion=2.5,
                          allocation="greedy_absolute", max_position_fraction=0.6, min_margin=0.04)
