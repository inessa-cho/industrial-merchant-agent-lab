# Smoke Experiment smoke-001

| | |
|---|---|
| Date | 2026-11-18 |
| Agent Lab | 0.1.0, commit `910c478` (clean) |
| Engine | `6cecf127da334d58f899dff865d5860c98337513`, 0.3.0, pinned, content 1.0.3, default config (all numbers are provisional baselines) |
| Command | `python3 -m im_agent_lab batch --experiment smoke-001 --agents all --seeds 1-20` |
| Data | `reports/smoke-001/` (`manifest.json`, `summary.json`, `summary.csv`, `paired.json`) |

**Purpose:** to verify correctness, termination, reproducibility, strategy differentiation, record generation and performance. This is **not** a balance study. Twenty seeds per agent is far too few to rank strategies, and nothing here was used to change the engine or its parameters.

## Checks

| Check | Result |
|---|---|
| Games completed | 280/280 (14 agents × 20 shared seeds). No failures, no incomplete games. |
| Invalid actions | 0 for every agent. |
| Forced day ends | 0. |
| Rerun of the whole experiment | Byte-identical `runs.jsonl` excluding `runtime`. |
| Replays (`hybrid/7`, `random/13`, `route_optimizer/20`, `aggressive/1`, `local/4`) | Identical. |
| Cross-platform | A 5-agent × 3-seed batch gave identical records on arm64 (Python 3.9, 3.15) and x86_64 (3.11). |
| Records | Schema-valid, about 2.1 KB each, 594 KB in total. |
| Wall time | 34.9 s for 280 games (about 480 games a minute, single process). |

## Results (final net worth in credits; starting cash 5,000)

| Agent | Median | Mean | SD | Min | Max | Moves/game | Ship upgrades |
|---|---|---|---|---|---|---|---|
| hybrid | 1,583,628 | 1,571,394 | 105,259 | 1,309,954 | 1,715,650 | 180 | 20/20 → tier 4 |
| growth | 1,204,799 | 1,220,490 | 73,138 | 1,092,951 | 1,341,243 | 180 | 20/20 → tier 4 |
| aggressive | 1,092,542 | 1,088,060 | 61,458 | 987,148 | 1,198,092 | 180 | 20/20 → tier 4 |
| inventory_optimizer | 461,668 | 463,634 | 40,731 | 408,764 | 539,917 | 180 | none |
| route_optimizer | 302,965 | 306,423 | 32,441 | 258,954 | 375,510 | 180 | none |
| arbitrage | 263,105 | 270,950 | 34,457 | 228,991 | 386,685 | 180 | none |
| trend | 257,459 | 254,830 | 21,991 | 199,971 | 295,319 | 180 | none |
| news | 257,557 | 268,678 | 32,466 | 237,143 | 375,453 | 180 | none |
| lifestyle | 253,762 | 262,641 | 27,228 | 228,237 | 343,607 | 180 | none (house and car in 20/20) |
| conservative | 232,655 | 234,335 | 20,474 | 196,996 | 287,051 | 180 | none (insured 20/20) |
| diversified | 181,080 | 180,046 | 17,118 | 142,320 | 221,017 | 180 | none |
| local | 10,281 | 11,060 | 3,163 | 6,235 | 19,831 | 15 | none |
| passive | 7,280 | 7,280 | 0 | 7,280 | 7,280 | 0 | none |
| random | 921 | 1,066 | 2,162 | −2,791 | 4,809 | 39 | 12/20 → tier 2 |

Selected paired comparisons on the same seeds, from `paired.json` (median difference, wins and losses, two-sided sign test). These are descriptive only.

| Comparison | Median difference | Wins–losses | Sign test p |
|---|---|---|---|
| hybrid − growth | +346,660 | 20–0 | <0.001 |
| growth − arbitrage | +930,892 | 20–0 | <0.001 |
| aggressive − growth | −119,944 | 1–19 | <0.001 |
| inventory_optimizer − arbitrage | +190,553 | 20–0 | <0.001 |
| route_optimizer − arbitrage | +43,773 | 16–4 | 0.012 |
| news − arbitrage | −3,477 | 9–11 | 0.82 |
| trend − arbitrage | −10,750 | 5–15 | 0.041 |
| conservative − arbitrage | −35,426 | 2–18 | <0.001 |
| lifestyle − arbitrage | −5,762 | 3–17 | 0.003 |
| diversified − arbitrage | −82,979 | 0–20 | <0.001 |
| local − passive | +3,001 | 19–1 | <0.001 |
| random − passive | −6,359 | 0–20 | <0.001 |

## Observations

These are descriptive and are not recommendations.

- **Strategies are clearly differentiated.** The baselines order as expected: random is below passive, which is below local, which is below the planners.
- **Capacity growth dominates the outcome.**
  - The three agents that upgrade the ship (hybrid, growth, aggressive) all reach tier 4 and finish 4 to 6 times higher than the best non-upgrading agent.
  - The first upgrade happens on Day 1 for all three: profit from three Day-1 trading visits plus the upgrade credit cover the 6,000 net cost.
  - This is the pattern Balance Lab item **OP-BAL-07** asks about. It is reported, not acted on.
- **Wealth outruns capacity.** Non-upgrading agents end with 180,000-460,000 credits in cash but trade at most 40 units per trip, so their cargo utilization is about 98%.
- **Accident counts are identical across seeds** for agents that move three times a day (7.65 on average). Accident draws come from the engine's own stream, so agents with the same move count share them, which keeps comparisons paired. Units lost differ with cargo size. Diversified loses about the same, because its 20% caps (8 units at capacity 40) are still above the floor-rounding threshold. OP-BAL-06 needs smaller caps; see the handoff.
- **Loans:** aggressive borrows the full 10,000 limit and repays by Day 58; hybrid borrows up to half. Debt at scoring is 0 for both.
- **Insurance:** conservative and hybrid insure (risk aversion ≥ 2.5); risk-neutral agents don't, because 4% × 25% × 80% < 2% at the baselines.
- **Day 60:** agents keep only small cargo at scoring (mean cargo component ≤ 11,000). The OP-EVAL-04 probe (`day60_buy_below_mean`) was off in this run.
- **News text adds little to arbitrage here** (9–11, p = 0.82). The generic reader is a weak signal by design.
