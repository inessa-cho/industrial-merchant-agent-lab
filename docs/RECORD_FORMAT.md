# Experiment Record Format (record schema 1.0)

This resolves lab item OP-AGENT-02, the run-record layout. File formats follow main repo OP-DATA-09: JSON, JSONL, and CSV only as a derived view.

## Layout

```
runs/<experiment_id>/            (git-ignored scratch; commit summaries deliberately, e.g. reports/<experiment_id>/)
  manifest.json                  experiment metadata (below)
  runs.jsonl                     one compact run record per game (schemas/run_record.schema.json), about 2 KB each
  summary.json                   per-agent statistics (im_agent_lab.metrics.summarize)
  summary.csv                    a flat view of summary.json
  traces.jsonl                   only with --trace: per-day public trajectories and action lists
```

Ordinary batches keep no engine state. A run record is about 2 KB, against about 400 KB for an engine save.

## manifest.json

| Field | Meaning |
|---|---|
| `experiment_id`, `record_schema_version`, `agent_lab_version`, `agent_lab_commit` | Lab identity. The commit gets a `+dirty` suffix if `im_agent_lab/` had local changes. |
| `engine` | `engine_commit`, `engine_version`, `pinned`, `pin_problems`, `engine_source_fingerprint` (SHA-256 of the engine package and config), `rng`, `content_version`, `content_fingerprint`, `engine_config_fingerprint`, `engine_overrides`, `engine_repository`, `python`, `platform` |
| `engine_lock` | A copy of `engine.lock.json`. |
| `agents` | `[{name, label, config}]`. Labels are unique and allow several configurations of one agent. |
| `engine_seeds` | The shared engine seed list, fixed before running. |
| `agent_seed_derivation` | `SHA-256("im-agent-lab/<experiment_id>/<label>/<engine_seed>")[:8] >> 1` |
| `limits`, `trace`, `games` | Termination limits used, and whether traces were written. |
| `runtime` | `wall_seconds` and `games_per_minute`. This is runtime metadata and is not deterministic. |

## runs.jsonl record

| Field | Meaning |
|---|---|
| `run_id` | `<experiment>/<label>/<engine_seed>` |
| `agent` | `name`, `version`, `category` (`standard`), `config` (complete, defaults merged), `seed`, `agent_lab_version`; plus `agent_label`. |
| `engine` | `commit`, `version`, `pinned`, `content_version`, `config_fingerprint`, `source_fingerprint`, `rng_version` |
| `engine_seed`, `agent_seed` | The two independent seeds. |
| `status` | `completed` (Day 60 ended), `incomplete` (`max_total_actions` or `game_not_finished`) or `failed` (`agent_exception`; `error` holds the message and a short traceback). Only `completed` records have a net worth, and summaries count the other two as failures. |
| `termination_reason` | `day_60_ended`, `max_total_actions`, `agent_exception` or `game_not_finished`. |
| `net_worth`, `components` | From the engine's final report: cash, cargo, house, car, ship, debt. |
| `final_cargo_lines` | The number of commodities still held at scoring (for OP-EVAL-04 studies). |
| `activity` | `actions` (including `end_day`), `buys`, `sells`, `moves`, `units_bought`, `units_sold`, `buy_volume`, `sell_volume`, `realized_trading_profit` (Σ sale value − units × the average purchase price shown before the sale), `mean_end_of_day_cargo_utilization`. |
| `ship` | `upgrades` `[{day, to_tier, cost}]`, `first_upgrade_day`, `final_tier`. |
| `finance` | `max_debt`, `loans_taken`, `interest_paid`. |
| `insurance` | `days_active_at_day_end`, `premiums_paid`, `compensation_received`. |
| `accidents` | `count`, `units_lost`. |
| `assets` | `house_held`, `house_value`, `car_held`, `car_upgrades`. |
| `invalid_actions` | `total`, `by_code` (engine error codes, plus `not_an_action`), `forced_day_ends`, `forced_reasons` (`max_actions_per_day`, `invalid_action_streak`, `repeated_invalid_action`). |
| `runtime.seconds` | Wall-clock time. This is the **only** non-deterministic field. |
| `trace`, `instrumentation` | Only when they were requested. |

Rerunning the same experiment gives byte-identical records apart from `runtime`. This is tested, and was checked on all 280 smoke-001 records and across arm64 and x86_64.
