"""Information-access contract checks. Practical source-level and behavioural checks, NOT a security sandbox."""
import ast, json, re, unittest
from pathlib import Path

from helpers import ROOT, ctx, registry, run_game, SpyAgent

STRATEGY_DIRS = [ROOT / "im_agent_lab/agents", ROOT / "im_agent_lab/utils"]
STRATEGY_FILES = [p for d in STRATEGY_DIRS for p in d.glob("*.py")] + [ROOT / "im_agent_lab/base.py"]
FORBIDDEN_MODULES = {"industrial_merchant", "im_agent_lab.engine", "im_agent_lab.runner", "os", "pathlib", "io", "subprocess",
                     "importlib", "shutil", "glob", "pickle", "socket", "urllib", "http", "sqlite3", "ctypes", "inspect", "gc"}
FORBIDDEN_NAMES = {"open", "__import__", "eval", "exec", "compile", "globals", "vars", "getattr", "setattr", "DiagnosticAccess",
                   "NewsPresentation", "Game", "PlayerInterface", "snapshot", "to_dict"}
FORBIDDEN_ATTRS = {"_PlayerInterface__game", "_NewsPresentation__game", "s", "rng_states", "DiagnosticAccess", "NewsPresentation",
                   "Game", "PlayerInterface", "snapshot", "to_dict", "from_dict", "news_schedule", "future_news", "all_markets_today"}


class TestSourceLevel(unittest.TestCase):
    def test_strategy_code_imports_nothing_privileged(self):
        for f in STRATEGY_FILES:
            tree = ast.parse(f.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        self.assertNotIn(a.name.split(".")[0], FORBIDDEN_MODULES, f"{f.name}: import {a.name}")
                if isinstance(node, ast.ImportFrom):
                    mod = ("." * node.level) + (node.module or "")
                    full = mod.replace("..", "im_agent_lab.").replace(".", "", 1) if mod.startswith(".") else mod
                    self.assertFalse(any(full == m or full.startswith(m + ".") or mod.lstrip(".") in ("engine", "runner") for m in FORBIDDEN_MODULES),
                                     f"{f.name}: from {mod} import ...")
                if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
                    self.fail(f"{f.name}: uses {node.id}")
                if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
                    self.fail(f"{f.name}: attribute .{node.attr}")

    def test_no_dataset_or_manifest_paths_in_strategy_code(self):
        pat = re.compile(r"data/|episodes|manifest|prompts|\.png|assets/|vendor|news-\d{3}|\.jsonl", re.I)
        for f in STRATEGY_FILES:
            for node in ast.walk(ast.parse(f.read_text())):
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and not (isinstance(node, ast.Expr)):
                    self.assertIsNone(pat.search(node.value) if not node.value.startswith(("\n", '"""')) and len(node.value) < 200 else None,
                                      f"{f.name}: string {node.value[:60]!r}")


class TestBehavioural(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spies = {}
        for name in ("arbitrage", "hybrid", "news", "random"):
            spy = SpyAgent(registry.create(name, seed=4))
            run_game(spy, 21, ctx())
            cls.spies[name] = spy

    def test_turns_carry_only_current_country_markets(self):
        for name, spy in self.spies.items():
            for t in spy.seen:
                obs = t["obs"]
                self.assertNotIn("observation_log", obs)                      # fast path: own memory only
                markets = {m["commodity"] for m in obs["market"]}
                self.assertLessEqual(markets, set(obs["unlocked_commodities"]))
                self.assertEqual(set(obs), {"day", "tier", "days_total", "phase", "country", "moves_left", "moves_per_day",
                                            "active_countries", "unlocked_commodities", "news", "market", "registered_not_open", "player"})

    def test_no_hidden_effects_ids_or_future_news(self):
        heads = {e["fictional_headline"]: None for e in map(json.loads, (ROOT / "vendor/industrial-merchant/data/news/episodes.jsonl").read_text().splitlines())}
        pat = re.compile(r"news-\d{3}|\.png|assets/|\"effects\"|\"rate\"|\"direction\"|episode")
        for name, spy in self.spies.items():
            seen_days = {}
            for t in spy.seen:
                txt = json.dumps(t)
                self.assertIsNone(pat.search(txt), (name, pat.search(txt) and txt[pat.search(txt).start() - 40:][:100]))
                seen_days[t["obs"]["day"]] = t["obs"]["news"]["headline"]
            self.assertEqual(len(set(seen_days.values())), len(seen_days))   # one (current) headline per day only
            self.assertTrue(set(seen_days.values()) <= set(heads))

    def test_no_live_remote_prices(self):
        """Compare against privileged truth (the test may use it): remote live prices never appear as current data."""
        im = ctx().im
        spy = SpyAgent(registry.create("arbitrage", seed=4))
        cap = {}

        def instrument(game, day):
            return {"remote": {k: v["price"] for k, v in im.DiagnosticAccess(game).all_markets_today().items()}}
        rec = run_game(spy, 22, ctx(), instrument=instrument)
        self.assertEqual(len(rec["instrumentation"]), 60)
        for t in spy.seen:
            here = t["obs"]["country"]
            self.assertTrue(all("country" not in m for m in t["obs"]["market"]))
            self.assertNotIn("all_markets", json.dumps(t))
        self.assertIsNone(re.search(r"remote|instrument", json.dumps(spy.seen)))

    def test_instrumentation_does_not_change_agent_inputs(self):
        a, b = SpyAgent(registry.create("hybrid", seed=4)), SpyAgent(registry.create("hybrid", seed=4))
        run_game(a, 23, ctx())
        im = ctx().im
        run_game(b, 23, ctx(), instrument=lambda g, d: im.DiagnosticAccess(g).day_snapshot())
        self.assertEqual(a.seen, b.seen)

    def test_agents_hold_no_engine_objects(self):
        im = ctx().im
        bad = (im.Game, im.PlayerInterface, im.DiagnosticAccess, im.NewsPresentation)
        for name in registry.names():
            agent = registry.create(name, seed=1)
            run_game(agent, 24, ctx())
            stack, seen = [agent.__dict__], set()
            while stack:
                o = stack.pop()
                if id(o) in seen:
                    continue
                seen.add(id(o))
                self.assertNotIsInstance(o, bad, name)
                if isinstance(o, dict):
                    stack += list(o.values())
                elif isinstance(o, (list, tuple, set)):
                    stack += list(o)
                elif hasattr(o, "__dict__") and not isinstance(o, type):
                    stack.append(o.__dict__)


if __name__ == "__main__":
    unittest.main()
