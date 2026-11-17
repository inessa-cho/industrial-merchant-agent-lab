# Roadmap

## Phase 0 — Initialization (current)

- [x] Repository and specifications
- [ ] No agent code in this phase

## Phase 1 — Engine binding

Blocked until the headless engine exists in `industrial-merchant`.

- Pin an exact engine commit hash
- Build a minimal runner: seed → game → agent loop → result

## Phase 2 — Baseline agents

- Random Trader
- Arbitrage Trader
- News Reactive Trader

## Phase 3 — Optimization agents

- Inventory Optimizer
- Route Optimizer

## Phase 4 — Risk and lifestyle profiles

- Conservative Trader
- Aggressive Trader
- Lifestyle Trader

## Phase 5 — Oracle upper bound

- Oracle agents using hidden state, reported separately

## Phase 6 — Evaluation

- Multi-seed comparison across agents
- Hand off agents to Balance Lab with pinned commits

## Hardware

- Development on Mac.
- Bulk runs on Flip-2 (CPU) after engine and agent code exist. Nothing is deployed to Flip-2 in Phase 0.
