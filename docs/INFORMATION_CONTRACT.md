# Information-Access Contract (standard agents)

This implements main repo OP-GAME-08, OP-GAME-09 and OP-GAME-13 and the engine's `AGENT_LAB_HANDOFF.md` §7a. **It is an experimental contract, not a security sandbox.** Python code running in the same process can read files and reach private attributes; the contract is kept by design, review and tests.

## What an agent receives

Agents never hold an engine object. For each decision the runner passes a `Turn`:

- `turn.obs`: a fresh `PlayerInterface.observe(include_log=False, include_news_history=False)`. It contains the current country's market (prices and inventory), the agent's own cash, cargo, debt, ship, insurance, house and car, the moves left, the active countries and unlocked commodities, and today's news headline and body.
- `turn.public` / `turn.rules`: `public_info()`. This holds the public rules and their numeric values, the countries and commodities, and the registered markets with their opening tiers.
- `turn.valid_actions()`: the public list of currently valid actions, fetched lazily.

The agent returns one action dict, or `None` to end the day. It receives the public `ActionResult` dict in `on_result` and the final report in `on_game_end`. Past observations and news are whatever the agent stored itself (`MarketMemory`, its own memory).

## What an agent must not use

- live prices or inventory of other countries;
- content dataset files (`data/**` in the engine), and episode, image or Midjourney manifests and prompts;
- episode IDs, image file names, hidden effect rates or affected-commodity lists, and future news;
- any lookup from approved headline or body text to effects;
- engine internals: `Game`, `game.s`, `DiagnosticAccess`, `NewsPresentation`, snapshots, `to_dict`/`from_dict`, and RNG state.

## How it is maintained

| Mechanism | Where |
|---|---|
| The runner gives agents only `Turn` objects. `PlayerInterface` stays inside the runner. | `runner.py` |
| Strategy code (`agents/`, `utils/`, `base.py`) imports no engine module, no `os`/`pathlib`/`io`/`subprocess`/`importlib`, and uses no `open`, `eval`, `getattr` or privileged names. | `tests/test_boundaries.py` (AST scan), plus a self-test showing that the scan catches violations |
| No dataset, manifest, prompt, image or `news-NNN` strings appear in strategy code, and no approved headline or body line appears anywhere in lab code. | `test_boundaries.py`, `test_agents.py` |
| Every observation agents receive is checked for episode IDs, image paths, effects and directions, for one current headline per day, and for the fixed public observation keys only. | `test_boundaries.py` (spy agent) |
| Privileged instrumentation (`run_game(..., instrument=fn)`) runs in the runner after the day ends. Its output is stored in the record only, and the agent's inputs are identical with and without it. | `test_boundaries.py` |
| After a full game, no agent holds a `Game`, `PlayerInterface`, `DiagnosticAccess` or `NewsPresentation` anywhere in its object graph. | `test_boundaries.py` |
| Agent randomness comes from its own SHA-256-derived PCG64 stream and never touches engine streams. Passive results do not change with the agent seed. | `rand.py`, `test_agents.py` |

Agents that need hidden information are **oracle** agents (EXPERIMENT_SPEC §2). They must set `category = "oracle"`, which the record schema currently rejects, and be reported separately. None exist yet.
