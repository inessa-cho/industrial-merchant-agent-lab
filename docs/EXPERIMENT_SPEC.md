# Experiment Specification

## 1. Agent Roster (Confirmed)

| Agent | Strategy idea |
|---|---|
| Random Trader | Random legal buys, sells, and moves. Baseline floor. |
| Arbitrage Trader | Buys where local price is low and sells where it is high across active countries. |
| News Reactive Trader | Trades on the day's news: buys commodities the news pushes up, sells those it pushes down, using only the news information visible to the player. |
| Inventory Optimizer | Focuses on cargo allocation under capacity and cash limits. |
| Conservative Trader | Low risk: avoids loans, keeps cash reserves, insures cargo. |
| Aggressive Trader | High risk: uses loans and full capacity, concentrates positions. |
| Lifestyle Trader | Trades, then spends on house and car upgrades. Tests personal-asset systems. |
| Route Optimizer | Plans the day's up to 3 moves to maximize profit across countries. |

Exact decision rules per agent are defined at implementation time and documented in each agent's source.

## 2. Information Rules (Confirmed)

- **Standard agents** may use only information a real player can see: current and past news, current local prices and inventories for visited / visible markets, own price history view, own player state, and the published rules.
- **Oracle agents** may use future news, hidden RNG state, or full future price paths. They exist only to estimate an upper performance bound.
- Oracle agents are kept in a separate category, labelled clearly, and never mixed with standard agents in rankings.

What a standard agent may observe follows the main repo's open items `OP-GAME-08` (visibility of other countries' prices and inventory) and `OP-GAME-09` (how much news effect data is shown). Standard agents must match those rules once decided.

IDs prefixed `OP-AGENT-` and `OP-IFACE-` are local to this lab; game-rule items use the main repo's `OP-*` IDs.

## 3. Experiment Topics (Confirmed)

- Route optimization using up to 3 country moves per day
- Commodity selection
- Buy and sell quantity optimization
- Cargo loading optimization under capacity limits

## 4. Metrics

Primary:

- Final net worth `N` (as defined in `GAME_SPEC.md`)

Secondary (candidate list, finalized at implementation):

- Net worth distribution across seeds (mean, median, percentiles)
- Net worth over time
- Share of profit from each commodity and country pair
- Loan usage, interest paid
- Insurance premiums paid vs. compensation received
- Moves used per day
- Personal-asset spending and final personal-asset value

## 5. Experiment Records

Each run records:

- Engine commit (from `industrial-merchant`)
- Agent Lab commit
- Agent name and agent parameters
- Engine configuration used
- Seed list
- Results and summary statistics

Open: `OP-AGENT-02` result file format and directory layout.

## 6. Determinism

- Given the same engine commit, config, seed, and agent commit, a run must reproduce exactly.
- Agents that use their own randomness (e.g. Random Trader) derive it from a seed recorded with the run.
