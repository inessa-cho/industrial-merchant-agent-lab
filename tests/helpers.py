import json, sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from im_agent_lab import registry  # noqa: E402
from im_agent_lab.base import Agent  # noqa: E402
from im_agent_lab.runner import EngineContext, run_game, run_batch  # noqa: E402


@lru_cache(maxsize=None)
def ctx():
    return EngineContext()


def ctx_with(overrides):
    return EngineContext(overrides=overrides)


class SpyAgent(Agent):
    """Wraps another agent and keeps a copy of every Turn observation it receives (for boundary tests)."""
    name = "spy"
    default_config = {}

    def __init__(self, inner):
        self.inner = inner
        self.seen = []
        super().__init__(seed=inner.seed)

    def reset(self, public=None):
        self.inner.reset(public)
        self.public_seen = public

    def decide(self, turn):
        self.seen.append(json.loads(json.dumps({"obs": turn.obs, "rules": turn.rules})))
        return self.inner.decide(turn)

    def on_result(self, action, result):
        self.inner.on_result(action, result)

    def describe(self):
        return self.inner.describe()
