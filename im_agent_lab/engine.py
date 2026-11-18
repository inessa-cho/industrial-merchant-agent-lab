"""Load the pinned Industrial Merchant engine (main repo OP-REPO-01).

The engine is never copied into this repository. ``engine.lock.json`` names the exact commit; the checkout
lives in ``vendor/industrial-merchant`` (``scripts/fetch_engine.sh``) or in ``$IM_ENGINE_PATH``. Before
importing, this module checks that the checkout's HEAD is the pinned commit, that tracked engine files are
unmodified, and that the engine reports the pinned version. A mismatch raises EnginePinError unless the caller
explicitly passes ``allow_unpinned=True``, in which case every record is labelled ``"pinned": false``.
"""
import hashlib, json, os, platform, subprocess, sys
from pathlib import Path

LAB_ROOT = Path(__file__).resolve().parents[1]
LOCK = json.loads((LAB_ROOT / "engine.lock.json").read_text())


class EnginePinError(RuntimeError):
    pass


def _git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, check=True).stdout.strip()


def engine_path():
    return Path(os.environ.get("IM_ENGINE_PATH") or LAB_ROOT / LOCK["checkout"]).resolve()


_loaded = None


def load(allow_unpinned=False):
    """Import and return ``(industrial_merchant_module, engine_metadata)``. Cached per process."""
    global _loaded
    if _loaded is not None:
        return _loaded
    path = engine_path()
    if not (path / "industrial_merchant" / "__init__.py").exists():
        raise EnginePinError(f"no engine checkout at {path}; run scripts/fetch_engine.sh")
    problems = []
    try:
        head = _git(path, "rev-parse", "HEAD")
        dirty = _git(path, "status", "--porcelain", "--untracked-files=no", "--", "industrial_merchant", "config", "data")
    except (OSError, subprocess.CalledProcessError) as e:
        head, dirty = None, ""
        problems.append(f"cannot verify git state: {e}")
    if head != LOCK["commit"]:
        problems.append(f"engine HEAD {head} != pinned {LOCK['commit']}")
    if dirty:
        problems.append("engine checkout has modified tracked files:\n" + dirty)
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
    import industrial_merchant as im
    if im.ENGINE_VERSION != LOCK["engine_version"]:
        problems.append(f"engine version {im.ENGINE_VERSION} != pinned {LOCK['engine_version']}")
    if problems and not allow_unpinned:
        raise EnginePinError("; ".join(problems))
    h = hashlib.sha256()
    for f in sorted((path / "industrial_merchant").glob("*.py")) + [path / "config/game_config.json", path / "config/engine_config.schema.json"]:
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    meta = {"engine_commit": head, "engine_version": im.ENGINE_VERSION, "pinned": not problems, "pin_problems": problems,
            "engine_source_fingerprint": h.hexdigest(), "rng": im.rng_record(),
            "python": platform.python_version(), "platform": f"{platform.system()}-{platform.machine()}"}
    _loaded = (im, meta)
    return _loaded
