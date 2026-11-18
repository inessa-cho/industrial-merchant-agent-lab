#!/usr/bin/env python3
"""Agent Lab benchmark: per-strategy runtime, decision overhead, observation calls, throughput, memory, output size.

    python3 bench/benchmark.py [--seeds 5] [--json out.json]
"""
import argparse, json, platform, resource, sys, time, tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from im_agent_lab import registry, AGENT_LAB_VERSION  # noqa: E402
from im_agent_lab.runner import EngineContext, run_game  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--json")
    a = ap.parse_args()
    t = time.perf_counter()
    ctx = EngineContext()
    res = {"agent_lab_version": AGENT_LAB_VERSION, "engine": {k: ctx.metadata()[k] for k in ("engine_commit", "engine_version")},
           "python": platform.python_version(), "machine": platform.machine(), "seeds_per_agent": a.seeds,
           "engine_context_load_ms": round((time.perf_counter() - t) * 1e3, 2), "agents": {}}
    observe_calls = [0]
    orig = ctx.im.PlayerInterface.observe

    def counting(self, *args, **kw):
        observe_calls[0] += 1
        return orig(self, *args, **kw)
    ctx.im.PlayerInterface.observe = counting
    for name in registry.names():
        t0 = time.perf_counter()
        agents = [registry.create(name, seed=s) for s in range(a.seeds)]
        init_ms = (time.perf_counter() - t0) / a.seeds * 1e3
        decide_s, total_s, actions, obs_calls, size = 0.0, 0.0, 0, 0, 0
        for s, agent in enumerate(agents):
            orig_decide = agent.decide
            box = [0.0]

            def timed(turn, f=orig_decide, box=box):
                t1 = time.perf_counter()
                try:
                    return f(turn)
                finally:
                    box[0] += time.perf_counter() - t1
            agent.decide = timed
            observe_calls[0] = 0
            t1 = time.perf_counter()
            rec = run_game(agent, 100 + s, ctx)
            total_s += time.perf_counter() - t1
            decide_s += box[0]
            actions += rec["activity"]["actions"]
            obs_calls += observe_calls[0]
            size += len(json.dumps(rec, separators=(",", ":")))
        n = a.seeds
        res["agents"][name] = {"init_ms": round(init_ms, 3), "seconds_per_game": round(total_s / n, 4),
                               "games_per_minute": round(60 * n / total_s, 1), "decision_share": round(decide_s / total_s, 3),
                               "decision_ms_per_game": round(decide_s / n * 1e3, 1), "actions_per_game": round(actions / n, 1),
                               "observe_calls_per_game": round(obs_calls / n, 1), "record_bytes": round(size / n)}
    ctx.im.PlayerInterface.observe = orig
    tracemalloc.start()
    run_game(registry.create("hybrid", seed=1), 7, ctx)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    res["peak_python_alloc_hybrid_game_kib"] = round(peak / 1024, 1)
    res["process_max_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)
    print(json.dumps(res, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
