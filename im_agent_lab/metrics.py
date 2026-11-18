"""Summary statistics over run records, and paired comparisons on shared engine seeds.

Descriptive only: small samples do not show that one strategy is better in general.
"""
import math
from statistics import mean, median, pstdev

QUANTILES = (0.05, 0.10, 0.25, 0.75, 0.90, 0.95)


def quantile(xs, q):
    """Linear interpolation between order statistics (type 7)."""
    s = sorted(xs)
    if not s:
        return None
    pos = (len(s) - 1) * q
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def _stats(xs):
    if not xs:
        return {"n": 0}
    out = {"n": len(xs), "mean": mean(xs), "median": median(xs), "sd": pstdev(xs) if len(xs) > 1 else 0.0,
           "min": min(xs), "max": max(xs)}
    out.update({f"p{int(q * 100):02d}": quantile(xs, q) for q in QUANTILES})
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in out.items()}


def summarize(records):
    by = {}
    for r in records:
        by.setdefault(r.get("agent_label", r["agent"]["name"]), []).append(r)
    out = {}
    for label, rs in sorted(by.items()):
        done = [r for r in rs if r["status"] == "completed"]
        nw = [r["net_worth"] for r in done]
        act = lambda k: _stats([r["activity"][k] for r in done if r["activity"][k] is not None])
        first_up = [r["ship"]["first_upgrade_day"] for r in done if r["ship"]["first_upgrade_day"] is not None]
        runtime = sum(r["runtime"]["seconds"] for r in rs)
        out[label] = {
            "agent": rs[0]["agent"]["name"], "games": len(rs), "completed": len(done),
            "completion_rate": round(len(done) / len(rs), 4),
            "status_counts": _count(r["status"] for r in rs), "termination_counts": _count(r["termination_reason"] for r in rs),
            "net_worth": _stats(nw),
            "components_mean": {k: round(mean(r["components"][k] for r in done), 2) for k in ("cash", "cargo", "house", "car", "ship", "debt")} if done else None,
            "activity": {k: act(k) for k in ("actions", "buys", "sells", "moves", "units_bought", "buy_volume",
                                              "realized_trading_profit", "mean_end_of_day_cargo_utilization")},
            "ship_upgrades": {"share_upgrading": round(len(first_up) / len(done), 4) if done else None, "first_upgrade_day": _stats(first_up),
                              "final_tier": _count(r["ship"]["final_tier"] for r in done)},
            "debt": {"max_debt": _stats([r["finance"]["max_debt"] for r in done]),
                     "interest_paid": _stats([r["finance"]["interest_paid"] for r in done]),
                     "share_borrowing": round(sum(r["finance"]["loans_taken"] > 0 for r in done) / len(done), 4) if done else None},
            "insurance": {"share_insured": round(sum(r["insurance"]["days_active_at_day_end"] > 0 for r in done) / len(done), 4) if done else None,
                          "premiums_paid": _stats([r["insurance"]["premiums_paid"] for r in done]),
                          "compensation_received": _stats([r["insurance"]["compensation_received"] for r in done])},
            "accidents": {"count": _stats([r["accidents"]["count"] for r in done]), "units_lost": _stats([r["accidents"]["units_lost"] for r in done])},
            "assets": {"share_house": round(sum(bool(r["assets"]["house_held"]) for r in done) / len(done), 4) if done else None,
                       "share_car": round(sum(bool(r["assets"]["car_held"]) for r in done) / len(done), 4) if done else None},
            "invalid_actions": _stats([r["invalid_actions"]["total"] for r in rs]),
            "forced_day_ends": _stats([r["invalid_actions"]["forced_day_ends"] for r in rs]),
            "runtime": {"seconds_total": round(runtime, 3), "seconds_per_game": round(runtime / len(rs), 4),
                        "games_per_minute": round(60 * len(rs) / runtime, 1) if runtime else None},
        }
    return out


def _count(xs):
    d = {}
    for x in xs:
        d[str(x)] = d.get(str(x), 0) + 1
    return dict(sorted(d.items()))


def paired(records, label_a, label_b):
    """Per-seed difference a - b of final net worth on seeds both completed; sign test (two-sided, exact)."""
    get = lambda lab: {r["engine_seed"]: r for r in records if r.get("agent_label", r["agent"]["name"]) == lab and r["status"] == "completed"}
    a, b = get(label_a), get(label_b)
    seeds = sorted(set(a) & set(b))
    diffs = [a[s]["net_worth"] - b[s]["net_worth"] for s in seeds]
    wins = sum(d > 0 for d in diffs)
    losses = sum(d < 0 for d in diffs)
    n = wins + losses
    p = min(1.0, 2 * sum(math.comb(n, k) for k in range(0, min(wins, losses) + 1)) / 2 ** n) if n else None
    return {"a": label_a, "b": label_b, "paired_seeds": len(seeds), "diff": _stats(diffs), "a_wins": wins, "b_wins": losses,
            "ties": len(diffs) - n, "sign_test_p_two_sided": round(p, 4) if p is not None else None,
            "note": "descriptive; a small seed set is not evidence that one strategy is generally better"}


CSV_COLS = ["agent_label", "agent", "games", "completed", "completion_rate", "nw_mean", "nw_median", "nw_sd", "nw_min", "nw_p05",
            "nw_p25", "nw_p75", "nw_p95", "nw_max", "actions_mean", "moves_mean", "buy_volume_mean", "cargo_util_mean",
            "share_upgrading", "first_upgrade_day_median", "max_debt_mean", "share_insured", "accidents_mean", "units_lost_mean",
            "invalid_mean", "forced_day_ends_mean", "seconds_per_game"]


def summary_csv(summary):
    rows = [",".join(CSV_COLS)]
    for label, s in summary.items():
        nw = s["net_worth"]
        g = lambda d, k: d.get(k, "") if d else ""
        vals = [label, s["agent"], s["games"], s["completed"], s["completion_rate"], g(nw, "mean"), g(nw, "median"), g(nw, "sd"),
                g(nw, "min"), g(nw, "p05"), g(nw, "p25"), g(nw, "p75"), g(nw, "p95"), g(nw, "max"),
                g(s["activity"]["actions"], "mean"), g(s["activity"]["moves"], "mean"), g(s["activity"]["buy_volume"], "mean"),
                g(s["activity"]["mean_end_of_day_cargo_utilization"], "mean"), s["ship_upgrades"]["share_upgrading"],
                g(s["ship_upgrades"]["first_upgrade_day"], "median"), g(s["debt"]["max_debt"], "mean"), s["insurance"]["share_insured"],
                g(s["accidents"]["count"], "mean"), g(s["accidents"]["units_lost"], "mean"), g(s["invalid_actions"], "mean"),
                g(s["forced_day_ends"], "mean"), s["runtime"]["seconds_per_game"]]
        rows.append(",".join("" if v is None else str(v) for v in vals))
    return "\n".join(rows) + "\n"
