#!/bin/zsh
# One process at a time.
cd ${0:A:h}
for deck in anvil-chorus zada-hedron-grinder broodfire-hatchery; do
  for mode in plain memo-on memo-off; do
    echo "== $deck $mode $(date -u +%FT%TZ) before: $(uptime)"
    nice uv run --offline python -B measure.py $deck $mode > /dev/null || exit 1
    echo "== $deck $mode $(date -u +%FT%TZ) after:  $(uptime)"
  done
done
echo done
