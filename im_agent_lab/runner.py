"""Complete-game runner: pinned engine + one agent + one engine seed -> one structured run record.

Agents receive only ``Turn`` objects built from the public PlayerInterface. No RunSave is attached, so batch
runs write no game files. Optional ``instrument`` callbacks get the Game object for privileged experiment
logging; they run in the runner, after the agent has acted, and their output never reaches the agent.
"""
import copy, json, time, traceback
from pathlib import Path

from . import AGENT_LAB_VERSION, RECORD_SCHEMA_VERSION, registry
from .base import Turn
from .engine import LOCK, load
from .rand import derive_seed

DEFAULT_LIMITS = {"max_actions_per_day": 150, "max_total_actions": 6000, "max_invalid_streak": 8, "max_repeat_invalid": 2}


class EngineContext:
    """Pinned engine + validated config/content, loaded once and shared by many games."""

    def __init__(self, overrides=None, allow_unpinned=False):
        self.im, self.meta = load(allow_unpinned=allow_unpinned)
        self.overrides = copy.deepcopy(overrides)
        self.config = self.im.Config.load(overrides=overrides)
        self.content = self.im.Content.load(self.config)

    def metadata(self):
        return {**self.meta, "engine_repository": LOCK["repository"], "content_version": self.content.content_version,
                "content_fingerprint": self.content.fingerprint, "engine_config_fingerprint": self.config.fingerprint,
                "engine_overrides": self.overrides}


def run_game(agent, engine_seed, ctx, limits=None, trace=False, instrument=None, run_id=None):
    lim = {**DEFAULT_LIMITS, **(limits or {})}
    im = ctx.im
    t0 = time.perf_counter()
    game = im.Game(engine_seed, ctx.config, ctx.content)
    player = im.PlayerInterface(game)
    public = player.public_info()
    agent.reset(copy.deepcopy(public))
    st = {"buys": 0, "sells": 0, "moves": 0, "units_bought": 0, "units_sold": 0, "buy_volume": 0.0, "sell_volume": 0.0,
          "realized_trading_profit": 0.0, "invalid_actions": 0, "invalid_by_code": {}, "forced_day_ends": 0,
          "accidents": 0, "units_lost": 0, "ship_upgrades": [], "car_upgrades": [], "max_debt": 0.0, "loans_taken": 0.0,
          "insurance_days": 0, "util_sum": 0.0, "util_days": 0, "actions": 0}
    status, reason, error = "completed", "day_60_ended", None
    days, instr = [], []
    total = 0

    def note(obs):
        st["max_debt"] = max(st["max_debt"], obs["player"]["debt"]["total"])

    while not player.is_finished():
        day_actions, streak, last_bad, repeats = 0, 0, None, 0
        day_log = [] if trace else None
        forced = None
        while True:
            obs = player.observe(include_log=False, include_news_history=False)
            note(obs)
            if total >= lim["max_total_actions"]:
                status, reason = "incomplete", "max_total_actions"
                break
            if day_actions >= lim["max_actions_per_day"]:
                forced = "max_actions_per_day"
                break
            try:
                action = agent.decide(Turn(obs, public, player.valid_actions))
            except Exception as e:
                status, reason, error = "failed", "agent_exception", f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}"
                break
            if action is None or (isinstance(action, dict) and action.get("type") == "end_day"):
                break
            res = player.act(action).to_dict() if isinstance(action, dict) else {
                "ok": False, "action": None, "error": {"code": "not_an_action", "message": repr(action)[:80]}, "details": {}, "seq": None}
            total += 1
            day_actions += 1
            _account(st, action, res, obs)
            if trace:
                day_log.append({"action": action, "ok": res["ok"], "error": res["error"]["code"] if res["error"] else None})
            try:
                agent.on_result(action, res)
            except Exception as e:
                status, reason, error = "failed", "agent_exception", f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}"
                break
            if res["ok"]:
                streak, last_bad, repeats = 0, None, 0
            else:
                streak += 1
                repeats = repeats + 1 if action == last_bad else 0
                last_bad = action
                if streak >= lim["max_invalid_streak"]:
                    forced = "invalid_action_streak"
                    break
                if repeats >= lim["max_repeat_invalid"]:
                    forced = "repeated_invalid_action"
                    break
        if status != "completed":
            break
        if forced:
            st["forced_day_ends"] += 1
            st.setdefault("forced_reasons", {})
            st["forced_reasons"][forced] = st["forced_reasons"].get(forced, 0) + 1
        obs = player.observe(include_log=False, include_news_history=False)
        st["util_sum"] += obs["player"]["cargo_used"] / obs["player"]["capacity"]
        st["util_days"] += 1
        st["insurance_days"] += obs["player"]["insurance"]["active"]
        res = player.end_day().to_dict()
        total += 1
        if trace:
            days.append({"day": obs["day"], "end_country": obs["country"], "cash": obs["player"]["cash"],
                         "debt": obs["player"]["debt"]["total"], "cargo_used": obs["player"]["cargo_used"],
                         "capacity": obs["player"]["capacity"], "actions": day_log, "forced_end": forced})
        if instrument:
            instr.append(instrument(game, obs["day"]))
        try:
            agent.on_result({"type": "end_day"}, res)
        except Exception as e:
            status, reason, error = "failed", "agent_exception", f"{type(e).__name__}: {e}"
            break
    final = player.final_report() if player.is_finished() else None
    if final is None and status == "completed":
        status, reason = "incomplete", "game_not_finished"
    try:
        agent.on_game_end(final, status)
    except Exception:
        pass
    st["actions"] = total
    rec = _record(agent, engine_seed, ctx, st, final, status, reason, error, time.perf_counter() - t0, run_id)
    if trace:
        rec["trace"] = days
    if instrument:
        rec["instrumentation"] = instr
    return rec


def _account(st, a, res, obs):
    t = a.get("type") if isinstance(a, dict) else None
    if not res["ok"]:
        st["invalid_actions"] += 1
        code = res["error"]["code"]
        st["invalid_by_code"][code] = st["invalid_by_code"].get(code, 0) + 1
        return
    d = res["details"]
    if t == "buy":
        st["buys"] += 1
        st["units_bought"] += d["quantity"]
        st["buy_volume"] += d["total"]
    elif t == "sell":
        st["sells"] += 1
        st["units_sold"] += d["quantity"]
        st["sell_volume"] += d["total"]
        held = obs["player"]["cargo"].get(a["commodity"])
        if held:
            st["realized_trading_profit"] += d["total"] - d["quantity"] * held["avg_purchase_price"]
    elif t == "travel":
        st["moves"] += 1
        if d["accident"]:
            st["accidents"] += 1
            st["units_lost"] += sum(d["lost"].values())
    elif t == "upgrade_ship":
        st["ship_upgrades"].append({"day": obs["day"], "to_tier": d["to_tier"], "cost": d["cost"]})
    elif t == "upgrade_car":
        st["car_upgrades"].append({"day": obs["day"], "to_tier": d["to_tier"]})
    elif t == "take_loan":
        st["loans_taken"] += d["amount"]
        st["max_debt"] = max(st["max_debt"], d["debt_total"])


def _record(agent, engine_seed, ctx, st, final, status, reason, error, seconds, run_id):
    meta = ctx.metadata()
    rec = {
        "record_schema_version": RECORD_SCHEMA_VERSION, "run_id": run_id,
        "agent": agent.describe() | {"agent_lab_version": AGENT_LAB_VERSION},
        "engine": {"commit": meta["engine_commit"], "version": meta["engine_version"], "pinned": meta["pinned"],
                   "content_version": meta["content_version"], "config_fingerprint": meta["engine_config_fingerprint"],
                   "source_fingerprint": meta["engine_source_fingerprint"], "rng_version": meta["rng"]["version"]},
        "engine_seed": engine_seed, "agent_seed": agent.seed,
        "status": status, "termination_reason": reason, "error": error,
        "net_worth": final["net_worth"] if final else None,
        "components": final["components"] if final else None,
        "final_cargo_lines": len(final["cargo"]) if final else None,
        "activity": {k: st[k] for k in ("actions", "buys", "sells", "moves", "units_bought", "units_sold")} |
                    {"buy_volume": round(st["buy_volume"], 1), "sell_volume": round(st["sell_volume"], 1),
                     "realized_trading_profit": round(st["realized_trading_profit"], 1),
                     "mean_end_of_day_cargo_utilization": round(st["util_sum"] / st["util_days"], 4) if st["util_days"] else None},
        "ship": {"upgrades": st["ship_upgrades"], "first_upgrade_day": st["ship_upgrades"][0]["day"] if st["ship_upgrades"] else None,
                 "final_tier": final["ship"]["tier"] if final else None},
        "finance": {"max_debt": round(st["max_debt"], 1), "loans_taken": round(st["loans_taken"], 1),
                    "interest_paid": final["totals"]["interest_paid"] if final else None},
        "insurance": {"days_active_at_day_end": st["insurance_days"], "premiums_paid": final["totals"]["premiums_paid"] if final else None,
                      "compensation_received": final["totals"]["compensation_received"] if final else None},
        "accidents": {"count": st["accidents"], "units_lost": st["units_lost"]},
        "assets": {"house_held": final["house"]["held"] if final else None, "house_value": final["house"]["value"] if final else None,
                   "car_held": final["car"]["held"] if final else None, "car_upgrades": st["car_upgrades"]},
        "invalid_actions": {"total": st["invalid_actions"], "by_code": dict(sorted(st["invalid_by_code"].items())),
                            "forced_day_ends": st["forced_day_ends"], "forced_reasons": st.get("forced_reasons", {})},
        "runtime": {"seconds": round(seconds, 4)},
    }
    return rec


# ---------------------------------------------------------------------- batches
def parse_agent_specs(specs):
    out = []
    for s in specs:
        if isinstance(s, str):
            s = {"name": s}
        out.append({"name": s["name"], "label": s.get("label", s["name"]), "config": s.get("config") or {}})
    labels = [s["label"] for s in out]
    if len(set(labels)) != len(labels):
        raise ValueError("agent labels must be unique within an experiment")
    return out


def agent_seed_for(experiment_id, label, engine_seed):
    return derive_seed("im-agent-lab", experiment_id, label, engine_seed)


def run_batch(agent_specs, engine_seeds, experiment_id, overrides=None, out_dir=None, trace=False, limits=None,
              ctx=None, progress=None):
    """Every agent on every engine seed (shared seeds for paired comparison). Fresh agent instance per game."""
    from . import metrics
    specs = parse_agent_specs(agent_specs)
    ctx = ctx or EngineContext(overrides=overrides)
    lim = {**DEFAULT_LIMITS, **(limits or {})}
    records = []
    t0 = time.perf_counter()
    for spec in specs:
        for seed in engine_seeds:
            agent = registry.create(spec["name"], spec["config"], agent_seed_for(experiment_id, spec["label"], seed))
            rec = run_game(agent, seed, ctx, lim, trace=trace, run_id=f"{experiment_id}/{spec['label']}/{seed}")
            rec["agent_label"] = spec["label"]
            records.append(rec)
            if progress:
                progress(rec)
    wall = time.perf_counter() - t0
    manifest = {"record_schema_version": RECORD_SCHEMA_VERSION, "experiment_id": experiment_id,
                "agent_lab_version": AGENT_LAB_VERSION, "agent_lab_commit": _lab_commit(),
                "engine": ctx.metadata(), "engine_lock": LOCK, "agents": specs, "engine_seeds": list(engine_seeds),
                "agent_seed_derivation": "SHA-256('im-agent-lab/<experiment_id>/<label>/<engine_seed>')[:8] >> 1",
                "limits": lim, "trace": trace, "games": len(records),
                "runtime": {"wall_seconds": round(wall, 3), "games_per_minute": round(60 * len(records) / wall, 1) if wall else None}}
    summary = metrics.summarize(records)
    if out_dir:
        write_outputs(Path(out_dir), manifest, records, summary)
    return manifest, records, summary


def write_outputs(out, manifest, records, summary):
    from . import metrics
    out.mkdir(parents=True, exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    with (out / "runs.jsonl").open("w") as f:
        for r in records:
            f.write(json.dumps({k: v for k, v in r.items() if k != "trace"}, sort_keys=True, separators=(",", ":")) + "\n")
    if any("trace" in r for r in records):
        with (out / "traces.jsonl").open("w") as f:
            for r in records:
                f.write(json.dumps({"run_id": r["run_id"], "trace": r.get("trace")}, separators=(",", ":")) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    (out / "summary.csv").write_text(metrics.summary_csv(summary))


def _lab_commit():
    import subprocess
    try:
        root = Path(__file__).resolve().parents[1]
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no", "--", "im_agent_lab"],
                               capture_output=True, text=True).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except Exception:
        return None
