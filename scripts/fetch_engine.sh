#!/bin/sh
# Check out the pinned engine commit into vendor/industrial-merchant (git-ignored).
#   scripts/fetch_engine.sh                      # from the repository URL in engine.lock.json
#   scripts/fetch_engine.sh ~/Development/industrial-merchant   # from a local clone (offline)
set -e
cd "$(dirname "$0")/.."
COMMIT=$(python3 -c "import json;print(json.load(open('engine.lock.json'))['commit'])")
SRC=${1:-$(python3 -c "import json;print(json.load(open('engine.lock.json'))['repository'])")}
DEST=vendor/industrial-merchant
if [ ! -d "$DEST/.git" ]; then
  mkdir -p vendor
  git clone --quiet --no-checkout "$SRC" "$DEST"
fi
git -C "$DEST" fetch --quiet "$SRC" "$COMMIT" 2>/dev/null || git -C "$DEST" fetch --quiet origin
git -C "$DEST" -c advice.detachedHead=false checkout --quiet "$COMMIT"
echo "engine pinned at $(git -C "$DEST" rev-parse HEAD) in $DEST"
