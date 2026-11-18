# Engine Interface

This document states what the Agent Lab (and Balance Lab) need from the `industrial-merchant` engine. It is a **requirements** document. The concrete API is defined in `industrial-merchant` when the engine is implemented; this lab adapts to it.

## 1. Principles (Confirmed)

- The engine in `industrial-merchant` is the single source of truth. The labs do not re-implement game rules or the economic model.
- The lab pins the engine to an **exact, full Git commit hash** of `industrial-merchant` (main repo `OP-REPO-01`, resolved). Branch names or tags alone are not a valid pin. The engine source is never copied into this repository.
- The engine must run **headless** (no UI) and **deterministically** from a master seed, using seeded PCG64 with independent named streams (main repo `OP-ECON-13`, resolved).

## 2. Required Capabilities

### Game lifecycle

- Create a new game from a master seed and a configuration (JSON, validated by JSON Schema)
- Advance to the next day (triggers news reveal, price update, inventory generation)
- Day 60 is a normal playable day; the game ends when the agent ends Day 60 (main repo `OP-GAME-05`)
- Detect game end after Day 60 and compute final net worth `N` with its breakdown (cash, cargo valuation per commodity with the mean price used, house, car, ship, debt)
- The final house valuation is computed once and stored; requesting the final report again returns identical values
- Report the RNG implementation and version used, for the experiment manifest

### Save and restore

- Serialize the complete game state, including every RNG stream state (main repo `OP-GAME-10`, resolved)
- Restore a serialized state; restoring and repeating the same action must give the same result
- Useful for agents that compare actions from a common state; such agents are oracle agents unless they only use player-visible information (see `EXPERIMENT_SPEC.md` §2)

### Observation (player-visible)

An observation contains only what a real player can see:

- Current day, active countries, moves remaining
- Today's news (title, body, and whatever effect information the UI reveals)
- Current country's local prices and current available inventory (after the agent's own buys and sells today)
- **No** current prices or inventory of other countries (main repo `OP-GAME-08`, resolved)
- The player's observation log: past prices and inventory per (country, commodity), each with its observation day; the same data the UI price history popup shows
- Player state: cash, cargo, average purchase prices, capacity, debt, insurance, ship, house, car
- The list of commodities registered in the current country (only these can be bought or sold there; main repo `OP-GAME-07`)

Cargo capacity is counted in abstract units: one commodity unit uses one capacity unit (main repo `OP-GAME-06`).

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

Every action returns success or a clear rejection reason (insufficient cash, insufficient inventory, no capacity, no moves left, commodity not registered in this country, invalid target, etc.). Selling a registered commodity is never rejected for zero local inventory.

### Oracle access (separate)

- A separate, explicitly named access path for hidden state (future news order, RNG state, future prices, other countries' current prices and inventory).
- Must not be reachable from the standard observation path, so that standard agents cannot accidentally use it.

### Logging

- Full per-day state snapshot export for analysis
- Price history for all commodities and countries

## 3. Non-requirements

- The engine does not need to know about agents.
- No network access, no LLM calls.

Serialized observations, states, and logs use JSON (single objects) and JSONL (streams of records), following main repo `OP-DATA-09`.

Resolved: `OP-IFACE-01`. The engine is an in-process Python library (`industrial_merchant`, main repo `docs/ENGINE_API.md`). The lab imports the pinned checkout through `im_agent_lab.engine` and gives agents only public `Turn` objects ([INFORMATION_CONTRACT.md](INFORMATION_CONTRACT.md)).
