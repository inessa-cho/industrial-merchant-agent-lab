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
- Detect game end after Day 60 and compute final net worth `N` with its breakdown

### Observation (player-visible)

An observation contains only what a real player can see:

- Current day, active countries, moves remaining
- Today's news (title, body, and whatever effect information the UI reveals)
- Current country's local prices and inventories
- Prices of other countries, only to the extent the game exposes them (main repo `OP-GAME-08`)
- Price history as exposed by the UI popup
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

- A separate, explicitly named access path for hidden state (future news order, RNG state, future prices).
- Must not be reachable from the standard observation path, so that standard agents cannot accidentally use it.

### Logging

- Full per-day state snapshot export for analysis
- Price history for all commodities and countries

## 3. Non-requirements

- The engine does not need to know about agents.
- No network access, no LLM calls.

Open: `OP-IFACE-01` language and binding (in-process library vs. CLI vs. other), `OP-IFACE-02` serialization format for observations and logs.
