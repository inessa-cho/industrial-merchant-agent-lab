# Agent Lab Benchmark 001

`python3 bench/benchmark.py --seeds 5` (raw data: `benchmark-001.json`). Run on 2026-11-18 on an Apple M1, macOS, Python 3.15.2, single process, against engine 0.3.0 at `6cecf127`. Each agent played 5 complete games (engine seeds 100-104). Flip-2 / Termux has not been measured.

| Measure | Value |
|---|---|
| Engine context: pin check, config and content load and validation | 53 ms, once per process |
| Agent construction | 0.01-0.02 ms |
| Peak Python allocation, one hybrid game | 1.8 MiB |
| Process maximum RSS, whole benchmark | 43 MiB (28 MiB for a 3-game hybrid batch) |
| smoke-001, 280 games, all 14 agents | 34.9 s, about 480 games a minute |

| Agent | s/game | games/min | decision share | decision ms/game | actions/game | observe calls/game | record bytes |
|---|---|---|---|---|---|---|---|
| aggressive | 0.070 | 858 | 0.22 | 15.2 | 639 | 699 | 2281 |
| arbitrage | 0.066 | 911 | 0.22 | 14.6 | 568 | 628 | 2166 |
| conservative | 0.087 | 691 | 0.20 | 17.2 | 830 | 890 | 2177 |
| diversified | 0.116 | 516 | 0.20 | 22.9 | 1424 | 1484 | 2170 |
| growth | 0.082 | 736 | 0.21 | 17.1 | 867 | 927 | 2281 |
| hybrid | 0.286 | 210 | 0.62 | 177.9 | 1331 | 1391 | 2299 |
| inventory_optimizer | 0.074 | 811 | 0.21 | 15.9 | 717 | 777 | 2180 |
| lifestyle | 0.067 | 892 | 0.21 | 14.3 | 564 | 624 | 2174 |
| local | 0.034 | 1763 | 0.04 | 1.4 | 115 | 175 | 1487 |
| news | 0.071 | 848 | 0.29 | 20.3 | 563 | 623 | 2161 |
| passive | 0.029 | 2070 | 0.00 | 0.0 | 60 | 120 | 1358 |
| random | 0.071 | 844 | 0.18 | 13.0 | 379 | 439 | 1494 |
| route_optimizer | 0.233 | 258 | 0.66 | 154.1 | 633 | 693 | 2172 |
| trend | 0.069 | 869 | 0.24 | 16.4 | 589 | 649 | 2162 |

- **Decision share** is the fraction of game time spent inside the agent's `decide`; the rest is the engine and the runner. For the planner traders it is about 20%, so the engine dominates.
- **Route planners are the most expensive.** `route_optimizer` and `hybrid` spend about 65% of their time choosing routes: up to 155 routes of at most 3 moves, simulated every visit. They were already sped up 1.75-1.9× (identical decisions) by building one estimate table per planning call. Further options, if Flip-2 needs them, are planning once per day instead of once per visit, or pruning routes.
- **Observation calls:** exactly one fast-path `observe(include_log=False, include_news_history=False)` per decision plus one per day end. Agents keep their own memory and never request the engine's full observation log.
- **Batch output:** about 1.4-2.3 KB per run record. No engine state and no save files are kept.
- **Termux:** the code is stdlib-only and single-threaded. Expect several times slower per core on the Flip's little cores; parallelism would come from running separate processes per seed range, which is not implemented yet.
