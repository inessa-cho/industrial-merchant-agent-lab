import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

from helpers import ROOT, Agent, ctx, ctx_with, registry, run_batch, run_game
from im_agent_lab import metrics
from im_agent_lab.registry import register


class LoopAgent(Agent):
    """Buys and sells one unit forever: must be stopped by the per-day budget."""
    name = "test_loop"
    default_config = {}

    def decide(self, turn):
        m = next((x for x in turn.obs["market"] if x["available"] > 0), None)
        held = turn.obs["player"]["cargo"]
        if m and m["commodity"] in held:
            return {"type": "sell", "commodity": m["commodity"], "quantity": 1}
        return {"type": "buy", "commodity": m["commodity"], "quantity": 1} if m else None


class InvalidAgent(Agent):
    name = "test_invalid"
    default_config = {"vary": False}

    def on_reset(self):
        self.n = 0

    def decide(self, turn):
        self.n += 1
        return {"type": "sell", "commodity": "steel", "quantity": 10 ** 6 + (self.n if self.config["vary"] else 0)}


class CrashAgent(Agent):
    name = "test_crash"
    default_config = {"day": 3}

    def decide(self, turn):
        if turn.obs["day"] == self.config["day"]:
            raise RuntimeError("strategy bug")
        return None


class GarbageAgent(Agent):
    name = "test_garbage"
    default_config = {}

    def decide(self, turn):
        return "buy everything"


class TestTermination(unittest.TestCase):
    def test_per_day_budget_stops_buy_sell_cycles(self):
        r = run_game(LoopAgent(seed=1), 1, ctx(), limits={"max_actions_per_day": 20})
        self.assertEqual(r["status"], "completed")
        self.assertEqual(r["invalid_actions"]["forced_day_ends"], 60)
        self.assertEqual(r["invalid_actions"]["forced_reasons"], {"max_actions_per_day": 60})
        self.assertEqual(r["activity"]["actions"], 60 * 21)

    def test_total_budget_marks_incomplete(self):
        r = run_game(LoopAgent(seed=1), 1, ctx(), limits={"max_actions_per_day": 50, "max_total_actions": 300})
        self.assertEqual((r["status"], r["termination_reason"]), ("incomplete", "max_total_actions"))
        self.assertIsNone(r["net_worth"])

    def test_invalid_streak_and_repeat_detection(self):
        r = run_game(InvalidAgent(seed=1), 2, ctx())
        self.assertEqual(r["status"], "completed")
        self.assertEqual(r["invalid_actions"]["forced_reasons"], {"repeated_invalid_action": 60})
        self.assertEqual(r["invalid_actions"]["total"], 60 * 3)
        r = run_game(InvalidAgent({"vary": True}, seed=1), 2, ctx())
        self.assertEqual(r["invalid_actions"]["forced_reasons"], {"invalid_action_streak": 60})
        self.assertEqual(r["invalid_actions"]["by_code"], {"insufficient_cargo": 60 * 8})

    def test_exceptions_and_garbage_are_failures_not_successes(self):
        r = run_game(CrashAgent(seed=1), 2, ctx())
        self.assertEqual((r["status"], r["termination_reason"]), ("failed", "agent_exception"))
        self.assertIn("strategy bug", r["error"])
        self.assertIsNone(r["net_worth"])
        g = run_game(GarbageAgent(seed=1), 2, ctx())
        self.assertEqual(g["status"], "completed")
        self.assertEqual(g["invalid_actions"]["by_code"], {"not_an_action": 180})
        s = metrics.summarize([dict(r, agent_label="crash"), dict(g, agent_label="garbage")])
        self.assertEqual(s["crash"]["completion_rate"], 0.0)
        self.assertEqual(s["crash"]["net_worth"], {"n": 0})


class TestBatch(unittest.TestCase):
    def test_batch_outputs_deterministic_and_valid(self):
        im = ctx().im
        schema = json.loads((ROOT / "schemas/run_record.schema.json").read_text())
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            before = set(os.listdir(ROOT))
            for d in (d1, d2):
                run_batch(["passive", "arbitrage", {"name": "random", "label": "random_b", "config": {"actions_per_day": 4}}],
                          [3, 4, 5], "test-exp", out_dir=d, ctx=ctx())
            self.assertEqual(set(os.listdir(ROOT)), before)                    # no game/autosave files anywhere
            self.assertEqual(sorted(os.listdir(d1)), ["manifest.json", "runs.jsonl", "summary.csv", "summary.json"])
            strip = lambda p: [{k: v for k, v in json.loads(l).items() if k != "runtime"} for l in Path(p).read_text().splitlines()]
            self.assertEqual(strip(Path(d1) / "runs.jsonl"), strip(Path(d2) / "runs.jsonl"))
            recs = [json.loads(l) for l in (Path(d1) / "runs.jsonl").read_text().splitlines()]
            self.assertEqual(len(recs), 9)
            for r in recs:
                self.assertEqual(im.schema.errors(r, schema) if hasattr(im, "schema") else __import__("industrial_merchant.schema").schema.errors(r, schema), [])
                self.assertEqual(r["engine"]["commit"], json.loads((ROOT / "engine.lock.json").read_text())["commit"])
                self.assertTrue(r["engine"]["pinned"])
                self.assertLess(len(json.dumps(r)), 6000)                     # compact: no engine state retained
            man = json.loads((Path(d1) / "manifest.json").read_text())
            self.assertEqual(man["engine_seeds"], [3, 4, 5])
            self.assertEqual(man["engine"]["content_version"], "1.0.3")
            self.assertEqual(man["engine"]["engine_version"], "0.3.0")
            self.assertIn("engine_source_fingerprint", man["engine"])
            self.assertTrue((Path(d1) / "summary.csv").read_text().startswith("agent_label,agent,games"))

    def test_shared_seeds_and_paired_comparison(self):
        _, recs, summary = run_batch(["passive", "arbitrage"], [6, 7, 8, 9], "pair", ctx=ctx())
        p = metrics.paired(recs, "arbitrage", "passive")
        self.assertEqual(p["paired_seeds"], 4)
        self.assertEqual(p["a_wins"], 4)
        self.assertEqual(p["sign_test_p_two_sided"], 0.125)
        seeds = {(r["agent_label"], r["engine_seed"]) for r in recs}
        self.assertEqual(seeds, {(a, s) for a in ("passive", "arbitrage") for s in (6, 7, 8, 9)})
        # agent seeds differ by label and engine seed; engine seeds are shared
        self.assertEqual(len({r["agent_seed"] for r in recs}), 8)

    def test_agents_do_not_affect_each_other(self):
        _, alone, _ = run_batch(["hybrid"], [10, 11], "iso", ctx=ctx())
        _, mixed, _ = run_batch(["random", "hybrid", "aggressive"], [10, 11], "iso", ctx=ctx())
        strip = lambda rs: [{k: v for k, v in r.items() if k not in ("runtime",)} for r in rs if r["agent_label"] == "hybrid"]
        self.assertEqual(strip(alone), strip(mixed))

    def test_alternative_engine_configuration(self):
        c2 = ctx_with({"start": {"cash": 20000}})
        r1 = run_game(registry.create("passive"), 3, ctx())
        r2 = run_game(registry.create("passive"), 3, c2)
        self.assertEqual(r2["components"]["cash"], 20000.0)
        self.assertNotEqual(r1["engine"]["config_fingerprint"], r2["engine"]["config_fingerprint"])

    def test_register_new_agent_without_touching_runner(self):
        @register
        class Tiny(Agent):
            name = "test_tiny"
            description = "test"
            default_config = {}

            def decide(self, turn):
                return None
        _, recs, _ = run_batch(["test_tiny"], [1], "reg", ctx=ctx())
        self.assertEqual(recs[0]["status"], "completed")

    def test_cli_batch_and_replay(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ)
            out = subprocess.run([sys.executable, "-m", "im_agent_lab", "batch", "--experiment", "cli", "--agents", "trend,local",
                                  "--seeds", "1-2", "--out", d], cwd=ROOT, capture_output=True, text=True, env=env)
            self.assertEqual(out.returncode, 0, out.stderr)
            rep = subprocess.run([sys.executable, "-m", "im_agent_lab", "replay", d, "--run-id", "cli/trend/2"], cwd=ROOT,
                                 capture_output=True, text=True)
            self.assertEqual(rep.returncode, 0, rep.stdout + rep.stderr)
            self.assertTrue(json.loads(rep.stdout)["identical"])


class TestEnginePin(unittest.TestCase):
    def test_pinned_engine_loaded(self):
        meta = ctx().metadata()
        lock = json.loads((ROOT / "engine.lock.json").read_text())
        self.assertEqual((meta["engine_commit"], meta["engine_version"], meta["pinned"]), (lock["commit"], lock["engine_version"], True))
        self.assertEqual(meta["rng"]["version"], lock["rng_version"])

    def test_wrong_commit_refused(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "clone", "-q", str(ROOT / "vendor/industrial-merchant"), d + "/e"], check=True)
            subprocess.run(["git", "-C", d + "/e", "checkout", "-q", "c76fcfd"], check=True)
            code = "import sys; sys.path.insert(0, %r)\nfrom im_agent_lab.engine import load, EnginePinError\n" \
                   "try:\n    load()\n    print('loaded')\nexcept EnginePinError as e:\n    print('refused', e)" % str(ROOT)
            out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "IM_ENGINE_PATH": d + "/e"}, capture_output=True, text=True)
            self.assertIn("refused", out.stdout, out.stderr)
            self.assertIn("!= pinned", out.stdout)

    def test_engine_api_used_by_agents_exists(self):
        im = ctx().im
        g = im.Game(1, ctx().config, ctx().content)
        pub = im.PlayerInterface(g).public_info()
        for k in ("countries", "commodities", "registered_markets", "rules"):
            self.assertIn(k, pub)
        for k in ("start", "ship", "bank", "insurance", "house", "car"):
            self.assertIn(k, pub["rules"])
        self.assertTrue({"buy", "sell", "travel", "end_day", "take_loan", "repay_loan", "set_insurance", "upgrade_ship",
                         "buy_house", "buy_car"} <= set(im.ACTION_TYPES))

    @unittest.skipUnless(os.environ.get("IM_RUN_ENGINE_SUITE"), "set IM_RUN_ENGINE_SUITE=1 to run the pinned engine's own tests")
    def test_pinned_engine_suite_and_content_validation(self):
        e = ROOT / "vendor/industrial-merchant"
        t = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "tests"], cwd=e, capture_output=True, text=True)
        self.assertEqual(t.returncode, 0, t.stderr[-2000:])
        v = subprocess.run([sys.executable, "-I", "scripts/validate/validate_data.py"], cwd=e, capture_output=True, text=True)
        self.assertIn("79/79 checks passed", v.stdout)


class TestSourceCheckerCatchesViolations(unittest.TestCase):
    def test_checker_flags_synthetic_violations(self):
        import ast
        import test_boundaries as tb
        bad = ["import industrial_merchant", "from ..engine import load", "open('data/news/episodes.jsonl')",
               "x = DiagnosticAccess(g)", "y = turn._PlayerInterface__game", "import os", "z = g.snapshot()"]
        for src in bad:
            flagged = False
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Import) and any(a.name.split(".")[0] in tb.FORBIDDEN_MODULES for a in node.names):
                    flagged = True
                if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in ("engine", "runner", "industrial_merchant"):
                    flagged = True
                if isinstance(node, ast.Name) and node.id in tb.FORBIDDEN_NAMES:
                    flagged = True
                if isinstance(node, ast.Attribute) and node.attr in tb.FORBIDDEN_ATTRS:
                    flagged = True
            self.assertTrue(flagged, src)


if __name__ == "__main__":
    unittest.main()
