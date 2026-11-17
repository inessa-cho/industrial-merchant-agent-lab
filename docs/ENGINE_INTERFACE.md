# Engine Interface

This document states what the Agent Lab (and Balance Lab) need from the `industrial-merchant` engine. It is a **requirements** document. The concrete API is defined in `industrial-merchant` when the engine is implemented; this lab adapts to it.

## 1. Principles (Confirmed)

- The engine in `industrial-merchant` is the single source of truth. The labs do not re-implement game rules or the economic model.
- The lab pins a specific engine version or commit. Mechanism: open (`OP-REPO-01` in the main repo).
- The engine must run **headless** (no UI) and **deterministically** from a seed.

## 2. Required Capabilities

### Game lifecycle

- Create a new game from a seed and a configuration
- Advance to the next day (triggers news reveal, price update, inventory generation)
- Detect game end after Day 60 and compute final net worth `N` with its breakdown (cash, cargo valuation per commodity with the mean price used, house, car, ship, debt)
- The final house valuation is computed once and stored; requesting the final report again returns identical values

### Observation (player-visible)

An observation contains only what a real player can see:

- Current day, active countries, moves remaining
- Today's news (title, body, and whatever effect information the UI reveals)
- Current country's local prices and current available inventory (after the agent's own buys and sells today)
- **No** current prices or inventory of other countries (main repo `OP-GAME-08`, resolved)
- The player's observation log: past prices and inventory per (country, commodity), each with its observation day; the same data the UI price history popup shows
- Player state: cash, cargo, average purchase prices, capacity, debt, insurance, ship, house, car

### Actions

- Buy commodity, quantity
- Sell commodity, quantity
- Move to country
- Ship upgrade
- Take loan, repay loan
- Purchase insurance (terms per main repo `OP-INS-*`)
- Buy / upgrade / sell house
- Buy / upgrade car (selling only if `OP-CAR-03` allows it)
- End day

Every action returns success or a clear rejection reason (insufficient cash, insufficient inventory, no capacity, no moves left, invalid target, etc.).

### Oracle access (separate)

- A separate, explicitly named access path for hidden state (future news order, RNG state, future prices, other countries' current prices and inventory).
- Must not be reachable from the standard observation path, so that standard agents cannot accidentally use it.

### Logging

- Full per-day state snapshot export for analysis
- Price history for all commodities and countries

## 3. Non-requirements

- The engine does not need to know about agents.
- No network access, no LLM calls.

Open: `OP-IFACE-01` language and binding (in-process library vs. CLI vs. other), `OP-IFACE-02` serialization format for observations and logs.
