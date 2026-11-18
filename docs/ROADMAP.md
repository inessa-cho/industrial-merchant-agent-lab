# Roadmap

## Phase 0 — Initialization (complete)

- [x] Repository and specifications

## Phase 1 — Engine binding

Complete 2026-11-18 (Agent Lab 0.1.0).

- [x] Pin an exact engine commit hash (`engine.lock.json`: `6cecf127`, engine 0.3.0)
- [x] Runner: seed → game → agent loop → result, plus batches, budgets, records, summaries and replay

## Phase 2 — Baseline agents

- [x] Random Trader
- [x] Arbitrage Trader
- [x] News Reactive Trader
- [x] Also implemented: Passive, Local, Trend (docs/AGENT_PORTFOLIO.md)

## Phase 3 — Optimization agents

- [x] Inventory Optimizer
- [x] Route Optimizer

## Phase 4 — Risk and lifestyle profiles

- [x] Conservative Trader
- [x] Aggressive Trader
- [x] Lifestyle Trader
- [x] Also implemented: Growth, Diversified, Hybrid

## Phase 5 — Oracle upper bound

- [ ] Oracle agents using hidden state, reported separately (not started)

## Phase 6 — Evaluation

- [x] Multi-seed comparison across agents: smoke-001 (14 agents × 20 shared seeds), paired comparisons
- [x] Hand off agents to Balance Lab with pinned commits (docs/BALANCE_LAB_HANDOFF.md)
- [ ] Larger runs and Flip-2 execution (not started; awaiting authorization)

## Hardware

- Development on Mac.
- Bulk runs on Flip-2 (CPU) after engine and agent code exist. Nothing is deployed to Flip-2 in Phase 0.
