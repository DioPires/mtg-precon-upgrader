#!/usr/bin/env bash
# Smoke test: the deck data checks, in order.
#   1. scripts/validate_deck_json.py (blocking; python3)
#   2. scripts/check_game_changers.py --offline (blocking; uv)
#   3. scripts/validate_strategy_ceiling.py (non-blocking warnings; python3)
# Exits 1 when check 1 or 2 fails, 0 otherwise.
#
# Requirements: python3, uv, and the Scryfall mirror priv_data/scryfall-oracle.json
# that the validator reads.
# Usage: ./scripts/smoke_test.sh

set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "=== Deck JSON Validation ==="
python3 "$ROOT/scripts/validate_deck_json.py" || exit 1
echo ""

echo "=== Game Changers and Bracket Floor Check ==="
# uv, not python3: the check imports scripts/scryfall_limit.py, which the
# system Python 3.9 cannot load.
uv run python "$ROOT/scripts/check_game_changers.py" --offline || exit 1
echo ""

echo "=== Strategy-Ceiling Check (DEC-309) ==="
python3 "$ROOT/scripts/validate_strategy_ceiling.py" || true
echo ""

echo "All blocking checks passed."
exit 0
