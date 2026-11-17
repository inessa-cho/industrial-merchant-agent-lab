# Industrial Merchant — Agent Lab

Virtual trader agents and strategy experiments for **Industrial Merchant**, a 60-day industrial commodity trading game.

> **Status:** Specification phase. No agents or engine bindings have been implemented yet.

## Purpose

- Build virtual trader agents with different strategies
- Experiment with trading strategies
- Optimize routes between countries (up to 3 moves per day)
- Optimize cargo loading
- Evaluate and compare agent performance

## Relationship to the main repository

- The game engine lives only in `industrial-merchant`, the single source of truth.
- This lab **does not** re-implement the economic engine. It runs agents against a pinned engine version or commit of `industrial-merchant`.
- Every experiment records the engine commit it ran against.

## Documentation

| Document | Contents |
|---|---|
| [EXPERIMENT_SPEC.md](docs/EXPERIMENT_SPEC.md) | Agent roster, information rules, metrics, experiment design |
| [ENGINE_INTERFACE.md](docs/ENGINE_INTERFACE.md) | What the lab needs from the engine, and the observation / action boundary |
| [ROADMAP.md](docs/ROADMAP.md) | Phased plan |

Game rules and economic model: see `industrial-merchant/docs/GAME_SPEC.md` and `industrial-merchant/docs/ECONOMIC_ALGORITHM.md`.
