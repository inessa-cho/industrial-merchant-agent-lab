# Experiment Specification

## 1. Agent Roster (Confirmed)

| Agent | Strategy idea |
|---|---|
| Random Trader | Random legal buys, sells, and moves. Baseline floor. |
| Arbitrage Trader | Buys where local price is low and sells where it is high, using current prices of the country it is in and dated past observations of other countries. |
| News Reactive Trader | Trades on the day's news: buys commodities the news pushes up, sells those it pushes down, using only the news information visible to the player. |
| Inventory Optimizer | Focuses on cargo allocation under capacity and cash limits. |
| Conservative Trader | Low risk: avoids loans, keeps cash reserves, insures cargo. |
| Aggressive Trader | High risk: uses loans and full capacity, concentrates positions. |
| Lifestyle Trader | Trades, then spends on house and car upgrades. Tests personal-asset systems. |
| Route Optimizer | Plans the day's up to 3 moves to maximize expected profit, using only observed (possibly stale) prices and the day's news. |

Exact decision rules per agent are defined at implementation time and documented in each agent's source and in [AGENT_PORTFOLIO.md](AGENT_PORTFOLIO.md). All eight roster agents are implemented, plus Passive, Local, Trend, Growth, Diversified and Hybrid.

## 2. Information Rules (Confirmed)

- **Standard agents** may use only information a real player can see: current and past news, current local prices and inventory of the country the agent is in, dated past observations of countries it has visited, own player state, and the published rules.
- Standard agents **cannot** see other countries' current prices or inventory. They must travel there to observe them (main repo `OP-GAME-08`, resolved). Each retained observation carries the day it was observed, and agents must treat it as stale information, not as the current price.
- Final cargo valuation uses Day 60 prices of all trading countries (main repo `OP-EVAL-01`, resolved). This is a scoring rule, not an observation; standard agents do not get access to those prices before or during Day 60 trading.
- **Oracle agents** may use future news, hidden RNG state, or full future price paths. They exist only to estimate an upper performance bound.
- Oracle agents are kept in a separate category, labelled clearly, and never mixed with standard agents in rankings.

How much news effect data a standard agent may see follows the main repo's open item `OP-GAME-09`. Standard agents must match that rule once decided.

IDs prefixed `OP-AGENT-` and `OP-IFACE-` are local to this lab; game-rule items use the main repo's `OP-*` IDs.

## 3. Experiment Topics (Confirmed)

- Route optimization using up to 3 country moves per day
- Commodity selection
- Buy and sell quantity optimization
- Cargo loading optimization under capacity limits

Resolved rules from the main repo that agents should exploit or respect:

- Selling increases local inventory for the rest of the day; inventory regenerates the next day (`OP-ECON-10`).
- Market coefficients differ per (country, commodity) pair (`OP-ECON-05`), so the cheapest country differs by commodity.
- Day 1 prices already include Day 1 news (`OP-GAME-03`).
- Day 60 is fully playable; scoring happens after the agent ends Day 60 (`OP-GAME-05`).
- One commodity unit uses one cargo unit (`OP-GAME-06`).
- Only commodities registered in a country can be traded there; selling a registered commodity works even at zero inventory (`OP-GAME-07`).
- House resale values are revealed only after committing and cannot be cancelled (`OP-HOUSE-04`). Lifestyle Trader decides to sell without knowing the value.

## 4. Metrics

Primary:

- Final net worth `N` (as defined in `GAME_SPEC.md` §9, with cargo valued at the cross-country Day 60 mean price, §9.1)

Secondary (candidate list, finalized at implementation):

- Net worth distribution across seeds (mean, median, percentiles)
- Net worth over time
- Share of profit from each commodity and country pair
- Loan usage, interest paid
- Insurance premiums paid vs. compensation received
- Moves used per day
- Share of final net worth held as unsold cargo, and its valuation vs. purchase cost (checks main repo `OP-EVAL-04`)
- Age of the price observations behind each trade decision
- Personal-asset spending and final personal-asset value

## 5. Experiment Records

Each run has a JSON manifest that records:

- Exact engine commit hash (from `industrial-merchant`; main repo `OP-REPO-01`)
- Exact Agent Lab commit hash
- RNG implementation and version (main repo `OP-ECON-13`)
- Agent name and agent parameters
- Engine configuration used
- Master seed list
- Results and summary statistics

File formats follow the main repo's `OP-DATA-09`: JSON for manifests, configuration, and results; JSONL for per-game or per-day logs; CSV only for optional human-readable summaries.

Resolved (2026-11-18, Agent Lab 0.1.0): `OP-AGENT-02` run-record layout. See [RECORD_FORMAT.md](RECORD_FORMAT.md): `runs/<experiment_id>/` with `manifest.json`, `runs.jsonl`, `summary.json`, `summary.csv` and optional `traces.jsonl`.

## 6. Determinism

- Given the same engine commit, config, seed, and agent commit, a run must reproduce exactly.
- Agents that use their own randomness (e.g. Random Trader) derive it from a seed recorded with the run, using the same stable-identifier derivation rule as the engine (never Python's built-in `hash()`). Agent randomness never draws from the engine's streams.
