"""Strategy registry. Register new agent classes without touching the runner:

    from im_agent_lab.registry import register
    @register
    class MyAgent(Agent): name = "my_agent"; ...
"""
_REGISTRY = {}


def register(cls):
    if not getattr(cls, "name", None) or cls.name in _REGISTRY and _REGISTRY[cls.name] is not cls:
        raise ValueError(f"agent name {getattr(cls, 'name', None)!r} missing or already registered")
    _REGISTRY[cls.name] = cls
    return cls


def get(name):
    _ensure()
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown agent {name!r}; known: {sorted(_REGISTRY)}") from None


def names():
    _ensure()
    return sorted(_REGISTRY)


def create(name, config=None, seed=0):
    return get(name)(config=config, seed=seed)


def _ensure():
    if _REGISTRY:
        return
    from .agents import baseline, portfolio
    for mod in (baseline, portfolio):
        for obj in vars(mod).values():
            if isinstance(obj, type) and getattr(obj, "description", "") and obj.__module__ == mod.__name__:
                register(obj)
