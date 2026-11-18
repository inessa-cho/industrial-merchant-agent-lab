# Balance Lab Handoff (Agent Lab 0.1.0)

How `industrial-merchant-balance-lab` runs Agent Lab agents against the pinned engine without changing either.

## 1. Install and import

- Requirements: Python ≥ 3.9 (tested on 3.9, 3.11 and 3.15; arm64 and x86_64) and git. The standard library is enough: no pip packages, network, GPU or LLM. This also covers Termux.
- Pin Agent Lab itself by exact commit (BALANCING_PROTOCOL §3), for example as a submodule or clone at that hash. Record it in the round manifest; `agent_lab_commit` is also written to every manifest.

```bash
git clone <agent-lab repo> agent-lab && git -C agent-lab checkout <agent-lab commit>
agent-lab/scripts/fetch_engine.sh                       # or: scripts/fetch_engine.sh /path/to/local/industrial-merchant (offline)
export PYTHONPATH=$PWD/agent-lab
python3 -m unittest discover -s agent-lab/tests -t agent-lab/tests   # 34 tests; one (the pinned engine suite) runs only with IM_RUN_ENGINE_SUITE=1
```

```python
from im_agent_lab import registry
from im_agent_lab.runner import EngineContext, run_game, run_batch
from im_agent_lab import metrics
```

## 2. Engine pin

- `engine.lock.json` names the engine commit (`6cecf127da334d58f899dff865d5860c98337513`, engine 0.3.0, content 1.0.3, save format 3, RNG `im-rng-1`).
- `scripts/fetch_engine.sh` checks that commit out into the git-ignored `vendor/industrial-merchant`. `IM_ENGINE_PATH` can point elsewhere.
- Before import, `im_agent_lab.engine.load()` verifies that HEAD equals the pin, that the engine's tracked `industrial_merchant/`, `config/` and `data/` are unmodified, and that `ENGINE_VERSION` matches. Otherwise it raises `EnginePinError`.
- `EngineContext(allow_unpinned=True)` bypasses the check and labels every record `"pinned": false`. Never use it for evidence.
- To move to a new engine, edit `engine.lock.json` (commit, versions) in a reviewed Agent Lab commit, re-run `fetch_engine.sh`, and re-run the tests.

## 3. Agents

- List them with `python3 -m im_agent_lab agents`. Definitions are in [AGENT_PORTFOLIO.md](AGENT_PORTFOLIO.md).
- Configure an agent by passing overrides of its `default_config`. Unknown keys raise `ValueError`.
- Strategy parameters belong to agents and are separate from engine balancing parameters.
- An agent spec is `{"name", "label", "config"}`. Use labels to run several configurations of one strategy in a single experiment.

```python
specs = ["passive", "arbitrage", {"name": "diversified", "label": "div_cap3", "config": {"max_position_units": 3}}]
```

To register a new strategy, no runner change is needed:

```python
from im_agent_lab.base import Agent
from im_agent_lab.registry import register
@register
class MyAgent(Agent):
    name, version, description, default_config = "my_agent", "0.1.0", "...", {"x": 1}
    def decide(self, turn):            # turn.obs, turn.rules, turn.public, turn.valid_actions()
        return None                    # one action dict, or None to end the day
```

## 4. Single games and batches

```python
ctx = EngineContext(overrides=None)                 # pinned engine, validated once, shared by all games
rec = run_game(registry.create("hybrid", seed=1), engine_seed=7, ctx=ctx)
manifest, records, summary = run_batch(specs, engine_seeds=range(1, 101), experiment_id="round-001-a",
                                       overrides="round-001/params.json", out_dir="runs/round-001-a")
```

```bash
python3 -m im_agent_lab batch --experiment round-001-a --agents all --seeds 1-100 --out runs/round-001-a --overrides params.json
python3 -m im_agent_lab batch --experiment div --agents diversified --agent-config 'diversified={"max_position_units": 3}' --seeds 1-50
```

- Every agent plays the **same engine seeds**: common random numbers for paired comparisons. Agents that move every day therefore see the same accident draws.
- Each game gets a fresh agent instance with seed `SHA-256(experiment, label, engine seed)`. Agents never share state, and one agent's games never affect another's.
- No game files are written: no `RunSave` is attached.
- Termination limits (`run_game(limits=...)` / `run_batch(limits=...)`):
  - `max_actions_per_day` (150): forced end of day, counted;
  - `max_total_actions` (6000): the run is `incomplete`;
  - `max_invalid_streak` (8) and `max_repeat_invalid` (2): forced end of day.
- Exceptions inside an agent mark the run `failed`. It is never counted as completed.

## 5. Alternative engine parameters

`EngineContext(overrides=dict_or_path)` passes Balance Lab parameter sets to the engine's `Config.load`. The engine deep-merges and validates them, rejects structural keys, and leaves the dataset untouched. The resolved configuration fingerprint and the overrides are written to the manifest and to each record (`engine.config_fingerprint`). One context per parameter set; agents are unchanged.

## 6. Reading results and reproducing a run

- Formats: [RECORD_FORMAT.md](RECORD_FORMAT.md) and `schemas/run_record.schema.json`.
- `python3 -m im_agent_lab summarize runs/X/runs.jsonl --paired hybrid,growth` prints summaries and paired comparisons. Paired comparisons report the per-seed difference, win counts and a two-sided sign test.
- `python3 -m im_agent_lab replay runs/X --run-id X/hybrid/7` reruns one game from the manifest (engine overrides, limits) and the record (agent config, both seeds), and reports whether the result is identical.
- Outputs are deterministic apart from runtime fields.

## 7. Diagnostic traces and instrumentation

- `--trace` / `trace=True` adds per-day public trajectories: cash, debt, cargo use, capacity, the actions with their results, and forced ends. They go in `traces.jsonl`, at about 40 to 120 KB per game, so enable them only on small samples.
- `run_game(..., instrument=fn)` calls `fn(game, day)` after each day ends. It receives the engine `Game`, so it may use privileged `DiagnosticAccess`, for example `day_snapshot()`. Results are stored in `record["instrumentation"]` and never reach the agent, which is tested.
- Instrumentation is for the harness only. A strategy that uses it is an oracle agent.

## 8. Information-access contract

See [INFORMATION_CONTRACT.md](INFORMATION_CONTRACT.md). Balance Lab evaluates agents as black boxes through `run_game`/`run_batch`. It must not edit agent code or give agents privileged objects. To vary a strategy, pass a config or register a new agent in Agent Lab.

## 9. Support for open investigations (not resolved here)

| Item | Suggested use |
|---|---|
| OP-BAL-01 copper/steel bias | `news` and `trend` against `arbitrage` on shared seeds; per-commodity profit needs `--trace` or `instrument` with `DiagnosticAccess.transactions()`. |
| OP-BAL-02 profit per slot | `inventory_optimizer` (credits per slot) against `arbitrage` (relative margin). |
| OP-BAL-03 late-game dominance | Traces from day 51 on: share of tier-4 goods in purchases. |
| OP-BAL-04 supply-chain strength | Compare agents under `content_overrides.edge_weight` parameter sets. |
| OP-BAL-05 / OP-EVAL-04 Day-60 valuation gap | Planner option `day60_buy_below_mean` (for example 0.05), compared with `day60_policy` `hold`/`sell_all`; `final_cargo_lines` and `components.cargo`. |
| OP-BAL-06 small-position accident losses | `diversified` with `max_position_units` 1-3 (below the 25% loss threshold) against uncapped, plus `accidents.units_lost`; vary `insurance.loss_rate` and `accident_probability_per_move`. |
| OP-BAL-07 ship upgrade credit and compounding | `growth` (benefit-tested upgrades) against `arbitrage` (none) against `aggressive` (eager plus loans); `ship.first_upgrade_day` and `ship.upgrades`; vary ship prices, capacities and `start.cash`. Early upgrades are already visible in smoke-001. |
| House exploit, OP-HOUSE-06 | `lifestyle` and `random` (sales); a dedicated resale-cycling agent would be an Agent Lab addition. |

## 10. Throughput (Mac M1, Python 3.15, single process)

About 0.03-0.12 s per game for most agents, and 0.23-0.29 s for route-planning agents. The 14-agent smoke round runs at about 480 games a minute. Process RSS is about 30-45 MiB. See `reports/BENCHMARK_001.md`. Not yet measured on Flip-2; expect several times slower per core.
