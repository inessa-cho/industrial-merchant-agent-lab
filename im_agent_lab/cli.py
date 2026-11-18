"""Command line:

    python3 -m im_agent_lab agents
    python3 -m im_agent_lab run --agent arbitrage --seed 7 [--agent-seed 1] [--trace]
    python3 -m im_agent_lab batch --experiment smoke-001 --agents all --seeds 1-20 [--out runs/smoke-001]
                                  [--overrides params.json] [--agent-config arbitrage='{"min_margin": 0.1}'] [--trace]
    python3 -m im_agent_lab summarize runs/smoke-001/runs.jsonl [--paired arbitrage,passive]
    python3 -m im_agent_lab replay runs/smoke-001 --run-id smoke-001/arbitrage/7
"""
import argparse, json, sys
from pathlib import Path

from . import metrics, registry
from .runner import EngineContext, run_batch, run_game


def parse_seeds(text):
    out = []
    for part in text.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="im_agent_lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("agents")
    r = sub.add_parser("run")
    r.add_argument("--agent", required=True)
    r.add_argument("--seed", type=int, required=True)
    r.add_argument("--agent-seed", type=int, default=0)
    r.add_argument("--config", default="{}", help="agent config JSON")
    r.add_argument("--overrides", help="engine parameter overrides JSON file")
    r.add_argument("--trace", action="store_true")
    b = sub.add_parser("batch")
    b.add_argument("--experiment", required=True)
    b.add_argument("--agents", default="all")
    b.add_argument("--seeds", required=True)
    b.add_argument("--out")
    b.add_argument("--overrides")
    b.add_argument("--agent-config", action="append", default=[], help="label=JSON (repeatable)")
    b.add_argument("--trace", action="store_true")
    s = sub.add_parser("summarize")
    s.add_argument("runs")
    s.add_argument("--paired", action="append", default=[], help="labelA,labelB")
    p = sub.add_parser("replay")
    p.add_argument("experiment_dir")
    p.add_argument("--run-id", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "agents":
        for n in registry.names():
            cls = registry.get(n)
            print(f"{n:20s} v{cls.version}  {cls.description}")
        return 0
    if a.cmd == "run":
        ctx = EngineContext(overrides=a.overrides)
        rec = run_game(registry.create(a.agent, json.loads(a.config), a.agent_seed), a.seed, ctx, trace=a.trace,
                       run_id=f"single/{a.agent}/{a.seed}")
        rec["agent_label"] = a.agent
        print(json.dumps(rec, indent=1))
        return 0 if rec["status"] == "completed" else 1
    if a.cmd == "batch":
        names = registry.names() if a.agents == "all" else a.agents.split(",")
        cfgs = dict(x.split("=", 1) for x in a.agent_config)
        specs = [{"name": n, "config": json.loads(cfgs.get(n, "{}"))} for n in names]
        out = a.out or f"runs/{a.experiment}"
        manifest, records, summary = run_batch(specs, parse_seeds(a.seeds), a.experiment, overrides=a.overrides, out_dir=out,
                                               trace=a.trace, progress=lambda r: print(f"{r['run_id']:40s} {r['status']:10s} {r['net_worth']}", file=sys.stderr))
        print(json.dumps({k: {"completed": v["completed"], "games": v["games"], "nw_median": v["net_worth"].get("median")} for k, v in summary.items()}, indent=1))
        print(f"wrote {out}", file=sys.stderr)
        return 0 if all(v["completed"] == v["games"] for v in summary.values()) else 1
    if a.cmd == "summarize":
        records = [json.loads(l) for l in Path(a.runs).read_text().splitlines() if l.strip()]
        out = {"summary": metrics.summarize(records), "paired": [metrics.paired(records, *x.split(",")) for x in a.paired]}
        print(json.dumps(out, indent=1))
        return 0
    if a.cmd == "replay":
        d = Path(a.experiment_dir)
        man = json.loads((d / "manifest.json").read_text())
        rec = next(json.loads(l) for l in (d / "runs.jsonl").read_text().splitlines() if json.loads(l)["run_id"] == a.run_id)
        ctx = EngineContext(overrides=man["engine"]["engine_overrides"])
        again = run_game(registry.create(rec["agent"]["name"], rec["agent"]["config"], rec["agent_seed"]), rec["engine_seed"], ctx,
                         limits=man["limits"], run_id=rec["run_id"])
        again["agent_label"] = rec["agent_label"]
        same = strip_runtime(again) == strip_runtime(rec)
        print(json.dumps({"run_id": a.run_id, "identical": same, "net_worth": again["net_worth"], "recorded": rec["net_worth"]}))
        return 0 if same else 1


def strip_runtime(r):
    r = json.loads(json.dumps(r))
    r.pop("runtime", None)          # wall-clock time is the only non-deterministic field
    return r


if __name__ == "__main__":
    sys.exit(main())
