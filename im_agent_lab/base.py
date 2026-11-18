"""Common agent interface.

An agent never holds an engine object. Each decision it receives a ``Turn``: a fresh public observation
(``PlayerInterface.observe(include_log=False, include_news_history=False)``), the static public rules, and a
lazy ``valid_actions()`` callable. It returns one action dict, or ``None`` to end the day. The runner executes
the action through the public PlayerInterface and reports the ``ActionResult`` dict back via ``on_result``.

Agents keep their own memory (prices they saw, news they read, their own actions). They must follow the
information-access contract in docs/INFORMATION_CONTRACT.md. This is an experimental contract, not a sandbox.
"""
import copy

from .rand import agent_rng


class Turn:
    __slots__ = ("obs", "rules", "public", "_valid", "_cache")

    def __init__(self, obs, public, valid_actions_fn):
        self.obs = obs
        self.public = public
        self.rules = public["rules"]
        self._valid = valid_actions_fn
        self._cache = None

    def valid_actions(self):
        if self._cache is None:
            self._cache = self._valid()
        return self._cache


class Agent:
    """Base class. Subclasses set ``name``, ``version`` and ``default_config`` and implement ``decide``."""

    name = "agent"
    version = "0.1.0"
    category = "standard"          # "standard" = public information only; oracle agents are not implemented
    description = ""
    default_config = {}

    def __init__(self, config=None, seed=0):
        unknown = set(config or {}) - set(self.default_config)
        if unknown:
            raise ValueError(f"{self.name}: unknown config keys {sorted(unknown)}")
        self.config = {**copy.deepcopy(self.default_config), **copy.deepcopy(config or {})}
        self.seed = seed
        self.reset()

    # ---- lifecycle
    def reset(self, public=None):
        """Clear all memory and reseed the agent RNG. Called by the runner before every game."""
        self.rng = agent_rng(self.name, self.seed)
        self.public = public
        self.memory = {}
        self.on_reset()

    def on_reset(self):
        pass

    def decide(self, turn):
        """Return one action dict, or None to end the day."""
        raise NotImplementedError

    def on_result(self, action, result):
        """``result`` is the public ActionResult dict: {ok, action, error, details, seq}."""

    def on_game_end(self, final_report, status):
        pass

    def describe(self):
        return {"name": self.name, "version": self.version, "category": self.category, "config": copy.deepcopy(self.config),
                "seed": self.seed}
