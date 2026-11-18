"""Upgrade timing keys (Agent Lab 0.2.0): upgrade_not_before_day and upgrade_max_tier.

Defaults must reproduce 0.1.0 behaviour exactly; delays and caps must be respected under every upgrade policy;
invalid or ineffective settings must be rejected at construction.
"""
import unittest

from helpers import ctx, registry, run_game

SEEDS = (11, 12, 13)


def play(name, config=None, seed=11):
    return run_game(registry.create(name, config or {}, 0), seed, ctx(), run_id=f"t-{name}-{seed}")


def strip(rec):
    rec = dict(rec)
    rec.pop("runtime", None)
    rec["agent"] = {k: v for k, v in rec["agent"].items() if k != "config"}
    return rec


class TestDefaults(unittest.TestCase):
    def test_defaults_present_and_neutral(self):
        for n in registry.names():
            a = registry.create(n, {}, 0)
            if "upgrade_policy" in a.config:
                self.assertEqual(a.config["upgrade_not_before_day"], 1, n)
                self.assertEqual(a.config["upgrade_max_tier"], 4, n)

    def test_explicit_defaults_equal_implicit(self):
        for name in ("growth", "aggressive", "hybrid"):
            for s in SEEDS[:2]:
                a = play(name, {}, s)
                b = play(name, {"upgrade_not_before_day": 1, "upgrade_max_tier": 4}, s)
                self.assertEqual(strip(a), strip(b), (name, s))
                self.assertTrue(a["ship"]["upgrades"], (name, s))   # the comparison is meaningful: these agents do upgrade

    def test_deterministic(self):
        cfg = {"upgrade_not_before_day": 7, "upgrade_max_tier": 3}
        self.assertEqual(strip(play("growth", cfg)), strip(play("growth", cfg)))


class TestDelay(unittest.TestCase):
    def test_no_upgrade_before_day_under_each_policy(self):
        cases = [("growth", {}), ("aggressive", {}), ("hybrid", {}),
                 ("arbitrage", {"upgrade_policy": "eager"}), ("arbitrage", {"upgrade_policy": "benefit", "upgrade_payback": 1.0})]
        for name, base in cases:
            for day in (5, 20):
                for s in SEEDS:
                    rec = play(name, {**base, "upgrade_not_before_day": day}, s)
                    days = [u["day"] for u in rec["ship"]["upgrades"]]
                    self.assertTrue(all(d >= day for d in days), (name, day, s, days))
                    self.assertTrue(days, (name, day, s))           # still upgrades once allowed

    def test_delay_changes_play(self):
        early = play("growth", {}, 11)["ship"]["first_upgrade_day"]
        late = play("growth", {"upgrade_not_before_day": 10}, 11)["ship"]["first_upgrade_day"]
        self.assertLess(early, 10)
        self.assertGreaterEqual(late, 10)


class TestTierCap(unittest.TestCase):
    def test_final_tier_never_exceeds_cap(self):
        for name, base in (("growth", {}), ("aggressive", {}), ("hybrid", {}), ("arbitrage", {"upgrade_policy": "eager"})):
            for cap in (2, 3):
                for s in SEEDS:
                    rec = play(name, {**base, "upgrade_max_tier": cap}, s)
                    tiers = [u["to_tier"] for u in rec["ship"]["upgrades"]]
                    self.assertLessEqual(rec["ship"]["final_tier"], cap, (name, cap, s))
                    self.assertTrue(all(t <= cap for t in tiers), (name, cap, s, tiers))
                    self.assertEqual(rec["ship"]["final_tier"], cap, (name, cap, s))   # these agents reach the cap

    def test_delay_and_cap_together(self):
        for s in SEEDS:
            rec = play("aggressive", {"upgrade_not_before_day": 15, "upgrade_max_tier": 3}, s)
            ups = rec["ship"]["upgrades"]
            self.assertTrue(ups and all(u["day"] >= 15 and u["to_tier"] <= 3 for u in ups), (s, ups))


class TestValidation(unittest.TestCase):
    def bad(self, name, cfg):
        with self.assertRaises(ValueError, msg=(name, cfg)):
            registry.create(name, cfg, 0)

    def test_rejects_invalid_values(self):
        for v in (0, 61, 2.0, True, "5", None):
            self.bad("growth", {"upgrade_not_before_day": v})
        for v in (0, 5, 3.0, False, "3", None):
            self.bad("growth", {"upgrade_max_tier": v})
        self.bad("growth", {"upgrade_policy": "sometimes"})

    def test_rejects_ineffective_combinations(self):
        self.bad("arbitrage", {"upgrade_not_before_day": 5})            # policy never
        self.bad("arbitrage", {"upgrade_max_tier": 3})                  # policy never
        self.bad("growth", {"upgrade_max_tier": 1})                     # cap forbids every upgrade
        self.bad("growth", {"upgrade_not_before_day": 55})              # after the last upgrade day
        self.bad("aggressive", {"upgrade_not_before_day": 60})

    def test_accepts_boundaries(self):
        registry.create("growth", {"upgrade_not_before_day": 54, "upgrade_max_tier": 2}, 0)
        registry.create("arbitrage", {"upgrade_policy": "never", "upgrade_not_before_day": 1, "upgrade_max_tier": 4}, 0)


if __name__ == "__main__":
    unittest.main()
