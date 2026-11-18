import copy, json, unittest

from helpers import ROOT, ctx, ctx_with, registry, run_game, SpyAgent
from im_agent_lab.utils.market import MarketMemory
from im_agent_lab.utils.news import NewsReader
from im_agent_lab.utils.cargo import allocate
from im_agent_lab.utils.finance import insurance_worth_it, upgrade_choice

ALL = registry.names()


class TestEveryAgent(unittest.TestCase):
    def test_all_agents_complete_60_days_with_public_actions(self):
        types = set(ctx().im.ACTION_TYPES)
        for name in ALL:
            r = run_game(registry.create(name, seed=11), 5, ctx(), trace=True)
            self.assertEqual(r["status"], "completed", (name, r["error"]))
            self.assertEqual(len(r["trace"]), 60, name)
            for d in r["trace"]:
                for a in d["actions"]:
                    self.assertIn(a["action"]["type"], types, name)
            self.assertIsNotNone(r["net_worth"])
            self.assertEqual(r["invalid_actions"]["forced_day_ends"], 0, (name, r["invalid_actions"]))

    def test_same_seed_same_decisions(self):
        for name in ALL:
            a = run_game(registry.create(name, seed=3), 9, ctx(), trace=True)
            b = run_game(registry.create(name, seed=3), 9, ctx(), trace=True)
            self.assertEqual(a["trace"], b["trace"], name)
            self.assertEqual(a["net_worth"], b["net_worth"], name)

    def test_agent_seed_matters_only_for_random_policies(self):
        r1 = run_game(registry.create("random", seed=1), 9, ctx(), trace=True)
        r2 = run_game(registry.create("random", seed=2), 9, ctx(), trace=True)
        self.assertNotEqual(r1["trace"], r2["trace"])
        p1 = run_game(registry.create("passive", seed=1), 9, ctx())
        p2 = run_game(registry.create("passive", seed=99), 9, ctx())
        self.assertEqual(p1["net_worth"], p2["net_worth"])      # agent seed cannot move engine randomness

    def test_instances_share_no_mutable_state(self):
        a = registry.create("hybrid", seed=1)
        b = registry.create("hybrid", seed=1)
        a.config["min_margin"] = 0.5
        self.assertNotEqual(b.config["min_margin"], 0.5)
        self.assertNotEqual(registry.get("hybrid").default_config["min_margin"], 0.5)
        run_game(a, 4, ctx())
        self.assertIsNone(b.mem)                                 # b never saw a's game
        ra = run_game(registry.create("hybrid", seed=1), 4, ctx())
        rb = run_game(b, 4, ctx())
        self.assertEqual(ra["net_worth"], rb["net_worth"])
        r_again = run_game(rb_agent := registry.create("hybrid", seed=1), 4, ctx())
        r_reuse = run_game(rb_agent, 4, ctx())                    # reset() clears memory between games
        self.assertEqual(r_again["net_worth"], r_reuse["net_worth"])

    def test_unknown_config_rejected(self):
        with self.assertRaises(ValueError):
            registry.create("arbitrage", {"min_margni": 0.1})
        with self.assertRaises(KeyError):
            registry.create("no_such_agent")


class TestHardSituations(unittest.TestCase):
    def test_insufficient_cash_full_cargo_and_tiny_ship(self):
        poor = ctx_with({"start": {"cash": 30}})
        tiny = ctx_with({"ship": {"tiers": [{"tier": 1, "capacity": 1, "upgrade_cost": 0, "base_value": 100},
                                            {"tier": 2, "capacity": 2, "upgrade_cost": 50000, "base_value": 50000}]}})
        for c in (poor, tiny):
            for name in ALL:
                r = run_game(registry.create(name, seed=2), 3, c)
                self.assertEqual(r["status"], "completed", (name, r["error"]))
                self.assertLessEqual(r["invalid_actions"]["total"], 120, name)

    def test_tier_transitions_and_new_markets_used(self):
        for name in ("arbitrage", "hybrid", "route_optimizer"):
            r = run_game(registry.create(name, seed=1), 8, ctx(), trace=True)
            dest = lambda lo, hi: {a["action"]["country"] for d in r["trace"] if lo <= d["day"] <= hi
                                   for a in d["actions"] if a["action"]["type"] == "travel" and a["ok"]}
            self.assertLessEqual(dest(1, 30), {"A", "B", "C"}, name)           # locked countries never reached
            self.assertTrue({"D", "E", "F"} <= dest(31, 60), (name, dest(31, 60)))   # each unlocked country is used

    def test_market_memory_staleness(self):
        public = ctx().im.Game(1, ctx().config, ctx().content).public_info()
        mem = MarketMemory(public)
        self.assertIsNone(mem.estimate("B", "steel", 5, 3.0))    # never observed
        mem.update({"day": 2, "country": "B", "market": [{"commodity": "steel", "price": 100.0, "available": 5}]})
        p, conf, age = mem.estimate("B", "steel", 5, 3.0)
        self.assertEqual((p, age), (100.0, 3))
        self.assertAlmostEqual(conf, 0.5)
        best = mem.best_sale("steel", "A", 5, 1, 3.0, 0.1, local_price=80.0)
        self.assertAlmostEqual(best[1], 90.0)                    # stale estimate shrunk toward the local price
        self.assertIsNone(mem.best_sale("steel", "A", 30, 1, 3.0, 0.1, local_price=80.0))   # too old
        self.assertEqual(mem.open_countries("lithium", 1), [])  # lithium opens in tier 2 (public rules)

    def test_allocation_and_finance_helpers(self):
        c = [{"commodity": "x", "price": 10, "margin": 1, "rel": 0.1, "available": 100},
             {"commodity": "y", "price": 100, "margin": 20, "rel": 0.2, "available": 3}]
        self.assertEqual(allocate(c, 1000, 10, mode="greedy_absolute"), [("y", 3), ("x", 7)])
        self.assertEqual(allocate(c, 1000, 10, mode="top1"), [("y", 3)])
        self.assertEqual(allocate(c, 1000, 10, max_units=2, mode="greedy_relative"), [("y", 2), ("x", 2)])
        rules = ctx().im.Game(1, ctx().config, ctx().content).public_info()["rules"]
        self.assertFalse(insurance_worth_it(rules, 1.0))         # 0.04 x 0.25 x 0.8 < 0.02 at the baselines
        self.assertTrue(insurance_worth_it(rules, 3.0))
        obs = {"player": {"ship": {"tier": 1, "value": 3000.0}, "cash": 10000.0, "capacity": 40}}
        self.assertEqual(upgrade_choice(rules, obs, 5.0, 50, 1.0, 1.0, 0), 2)
        self.assertIsNone(upgrade_choice(rules, obs, 0.0, 50, 1.0, 1.0, 0))


class TestNewsReader(unittest.TestCase):
    def setUp(self):
        self.public = ctx().im.Game(1, ctx().config, ctx().content).public_info()
        self.r = NewsReader(self.public)

    def test_generic_rules_on_invented_text(self):
        s = self.r.analyze({"headline": "Copper prices surge to a record as smelters halt", "body": ["Steel demand jumps.",
                            "A glut of crude oil sends tanker rates lower.", "Nothing else happened."]})
        self.assertGreater(s["copper"]["score"], 0)
        self.assertGreater(s["steel"]["score"], 0)
        self.assertLess(s["crude_oil"]["score"], 0)
        self.assertEqual(self.r.analyze({"headline": "A quiet day", "body": ["", "", ""]}), {})

    def test_no_episode_text_in_agent_code(self):
        """News agents must not memorize approved episodes: no approved headline or body line appears in lab code.
        (The test itself may read the dataset; agent code must not.)"""
        eps = [json.loads(l) for l in (ROOT / "vendor/industrial-merchant/data/news/episodes.jsonl").read_text().splitlines()]
        src = "\n".join(p.read_text() for p in (ROOT / "im_agent_lab").rglob("*.py")).lower()
        for e in eps:
            for text in [e["fictional_headline"]] + e["fictional_body"]:
                self.assertNotIn(text.lower()[:40], src, e["episode_id"])

    def test_reader_works_on_real_news_text_from_observations(self):
        spy = SpyAgent(registry.create("news", seed=1))
        run_game(spy, 12, ctx())
        signals = [self.r.analyze(t["obs"]["news"]) for t in spy.seen[::10]]
        self.assertTrue(any(signals))


if __name__ == "__main__":
    unittest.main()
