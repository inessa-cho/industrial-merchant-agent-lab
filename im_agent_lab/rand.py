"""Agent-side randomness, independent of every engine stream (Agent Lab EXPERIMENT_SPEC §6).

Uses the engine's portable PCG64 *algorithm* (bit-identical across platforms) but its own seed derivation:
    SHA-256(b"im-agent-lab/agent-rng/v1/" + agent_name + b"/" + decimal(agent_seed)) -> initstate, initseq
so an agent never draws from, or shifts, an engine stream. Python's built-in hash() is never used.
"""
import hashlib

from .engine import load

AGENT_RNG_VERSION = "im-agent-rng-1"


def agent_rng(agent_name, agent_seed):
    im, _ = load()
    from industrial_merchant.rng import PCG64       # algorithm only; the engine's game streams are not reachable here
    if not isinstance(agent_seed, int) or agent_seed < 0:
        raise ValueError("agent_seed must be a non-negative integer")
    d = hashlib.sha256(b"im-agent-lab/agent-rng/v1/" + agent_name.encode() + b"/" + str(agent_seed).encode()).digest()
    return PCG64.from_seed(int.from_bytes(d[:16], "big"), int.from_bytes(d[16:], "big"))


def derive_seed(*parts):
    """Stable 63-bit seed from labelled parts (experiment id, agent name, engine seed, ...)."""
    d = hashlib.sha256("/".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(d[:8], "big") >> 1
