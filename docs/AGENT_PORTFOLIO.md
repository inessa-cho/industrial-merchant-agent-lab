# Agent Portfolio (Agent Lab 0.1.0)

There are 14 standard agents, all version 0.1.0. They implement every agent in the approved roster ([EXPERIMENT_SPEC.md](EXPERIMENT_SPEC.md) §1) and add six from the Phase 2 proposal. Oracle agents (roadmap Phase 5) are not implemented. List them with `python3 -m im_agent_lab agents`.

Eleven traders are configurations of one shared core, `PlannerAgent` in `agents/planner.py`. On each visit (day, country, moves left) it works through four phases:

1. **Sell** holdings that meet its target price.
2. **Manage** insurance, loans and repayment, ship upgrades, and the house and car.
3. **Buy** goods expected to sell higher elsewhere.
4. **Move** to the best destination, or end the day.

Estimates come only from the agent's own dated observations, discounted by age (`half_life_days`), plus generic news-text signals and its own observed trends. The full parameter list is `BASE_CONFIG`.

| Agent | Origin | Strategy |
|---|---|---|
| `passive` | Phase 2 | Ends every day without acting. This is the non-trading baseline. |
| `random` | Roster (Random Trader) | Picks seeded random valid actions with random quantities and amounts, up to `actions_per_day` (8) and with a 10% chance of ending the day at each decision. |
| `local` | Phase 2 | An inexperienced player. Buys up to two goods priced 3% below its own observed local average, sells at a 5% markup, and moves to the next country every 4 days. |
| `arbitrage` | Roster | Buys where the local price is at least 6% below its stale-discounted observations elsewhere, then travels to the best known destination. |
| `trend` | Phase 2 | Arbitrage plus momentum from its own price history (4-observation lookback). `trend_mode: mean_reversion` is available. |
| `news` | Roster (News Reactive Trader) | Arbitrage biased by `NewsReader` signals. These come from generic commodity vocabulary and directional words in the visible headline and body. |
| `inventory_optimizer` | Roster | Fills cargo across several goods by expected credits per cargo slot (`greedy_absolute`), under cash and capacity limits. |
| `route_optimizer` | Roster | Enumerates routes of up to the day's remaining moves (at most 3) and simulates them in order: cargo sold at one stop is gone, and goods bought at a stop are sold later on the route. It buys for the chosen route. |
| `growth` | Phase 2 | Arbitrage plus ship upgrades as soon as the upgrade's estimated gain covers its cost. The gain is based on the agent's realized margin per unit; there are no loans. |
| `conservative` | Roster | Keeps 30% of starting cash in reserve, takes no loans, requires an 8% margin, caps each good at 50% of capacity, and insures because risk aversion 3 makes cover worth the premium. |
| `aggressive` | Roster | Borrows to the loan limit until day 45, concentrates on the single best margin, upgrades eagerly while keeping 60% of starting cash as working capital, and repays from day 58. |
| `diversified` | Phase 2 | Caps each good at 20% of capacity (`max_position_fraction`; `max_position_units` is also available), which suits the small-position accident study OP-BAL-06. |
| `lifestyle` | Roster | Arbitrage, then buys the most expensive house and car it can afford once cash is 2× (house) or 3× (car) their price, from day 15. |
| `hybrid` | Phase 2 | An experienced player: route planning, news, trends, benefit-tested upgrades, loans up to 50% of the limit, insurance (risk aversion 2.5), 60% position caps. |

## Deviations from the Phase 2 proposal

- The proposal's Random Agent, Arbitrage Trader, News Trader, Conservative Trader and Aggressive Trader are the approved roster agents of the same role. They are not duplicated.
- The roster's Inventory Optimizer, Route Optimizer and Lifestyle Trader were not in the proposal. They are implemented because they are approved.
- Diversified Trader and Inventory Optimizer overlap partly, since both spread cargo. They differ in objective: position caps versus credits per slot. Both are kept.
- Growth and Aggressive both reinvest. Growth upgrades only when the expected gain covers the cost, without loans; Aggressive borrows and upgrades eagerly.

## Shared utilities (`im_agent_lab/utils`)

| Module | Provides |
|---|---|
| `market.py` | `MarketMemory`: a dated cache of own observations, age-based confidence, best sale elsewhere (shrunk toward the local price), mean of known prices (a Day 60 valuation proxy), own trend, staleness per country, and open markets by tier from the public rules. |
| `news.py` | `NewsReader`: sentence-level matching of generic commodity vocabulary and up/down words, with confidence and weak same-category spillover. There is no episode table. |
| `finance.py` | Spendable cash after a reserve, insurance worth-it (risk-weighted cover against premium, from public rules), ship upgrade choice (expected gain against cost net of the shown ship value), loan amount, repayment. |
| `cargo.py` | Allocation under cash, capacity, availability and per-commodity caps (`top1`, `greedy_relative`, `greedy_absolute`). |

Agents never re-implement engine validation or economic formulas. They choose feasible-looking quantities from the observation, and the engine validates every action.

## Known strategy limitations

These are heuristics, not optimal policies:

- `news` reads text with simple vocabulary and is often wrong. In smoke-001 it differed little from `arbitrage`.
- `trend` has only its own sparse observations to work from.
- Estimates for markets the agent has not visited are missing until it explores.
- `random` borrows and buys houses at random, so it is a floor, not a player model.
