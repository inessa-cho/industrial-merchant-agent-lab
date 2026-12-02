# Industrial Merchant — Agent Lab

Virtual trader agents and strategy experiments for **Industrial Merchant**, a 60-day industrial commodity trading game.

> **Status:** Agent Lab 0.2.0 (0.1.0 plus configurable upgrade timing: `upgrade_not_before_day`, `upgrade_max_tier`; see docs/AGENT_PORTFOLIO.md). Agent Lab 0.1.0 was implemented first. There are 14 deterministic standard agents and a runner for single games and batches against the pinned engine (`industrial-merchant` `6cecf127`, engine 0.3.0). Records, summaries and the smoke experiment smoke-001 are in place. Oracle agents are not implemented yet.

## Quick start

Requires Python 3.9 or newer and git. The standard library is enough: no pip packages, network, GPU or LLM.

```bash
scripts/fetch_engine.sh                               # check out the pinned engine into vendor/ (or pass a local clone path)
```

```bash
python3 -m im_agent_lab agents                        # list strategies
```

```bash
python3 -m im_agent_lab run --agent hybrid --seed 7   # one game, one JSON record
```

```bash
python3 -m im_agent_lab batch --experiment smoke-001 --agents all --seeds 1-20 --out runs/smoke-001
```

```bash
python3 -m im_agent_lab replay runs/smoke-001 --run-id smoke-001/hybrid/7
```

```bash
python3 -m unittest discover -s tests -t tests        # 34 tests (IM_RUN_ENGINE_SUITE=1 also runs the pinned engine's suite)
```

```bash
python3 bench/benchmark.py
```

## Relationship to the main repository

- The game engine lives only in `industrial-merchant`, the single source of truth. This lab never re-implements or copies it.
- `engine.lock.json` pins an exact engine commit. `im_agent_lab.engine` refuses to run against any other commit or a modified checkout.
- Every record carries the engine commit and version, the content version, the config fingerprint and the engine source fingerprint.

## Documentation

| Document | Contents |
|---|---|
| [BALANCE_LAB_HANDOFF.md](docs/BALANCE_LAB_HANDOFF.md) | How Balance Lab installs, pins, configures and runs agents, and reads and reproduces results |
| [AGENT_PORTFOLIO.md](docs/AGENT_PORTFOLIO.md) | The 14 strategies, shared utilities and deviations from the proposal |
| [INFORMATION_CONTRACT.md](docs/INFORMATION_CONTRACT.md) | What agents may and may not use, and how that is checked (not a sandbox) |
| [RECORD_FORMAT.md](docs/RECORD_FORMAT.md) | Manifest, run record and summary formats (`schemas/run_record.schema.json`) |
| [EXPERIMENT_SPEC.md](docs/EXPERIMENT_SPEC.md) | Agent roster, information rules, metrics, experiment design |
| [ENGINE_INTERFACE.md](docs/ENGINE_INTERFACE.md) | What the lab needs from the engine |
| [ROADMAP.md](docs/ROADMAP.md) | Phased plan |
| [reports/SMOKE_001.md](reports/SMOKE_001.md), [reports/BENCHMARK_001.md](reports/BENCHMARK_001.md) | First smoke experiment and benchmark |

Game rules and the economic model are in `industrial-merchant/docs/GAME_SPEC.md` and `industrial-merchant/docs/ECONOMIC_ALGORITHM.md`.

## License

[MIT](LICENSE). The engine and game content are licensed separately in `industrial-merchant` (code MIT; game content and artwork all rights reserved).
