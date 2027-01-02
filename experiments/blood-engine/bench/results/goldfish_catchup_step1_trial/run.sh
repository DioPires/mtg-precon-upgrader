#!/bin/zsh
# Each deck's request to the unchanged binary and to the trial's; their answers compared byte for byte.
here=${0:a:h}; name=${1:-trial}
for deck in anvil-chorus zada-hedron-grinder broodfire-hatchery; do
  for side in base $name; do
    $here/bin/$side/goldfish < $here/requests/$deck.request.json > $here/runs/$deck.$side.stdout.json 2> $here/runs/$deck.$side.stderr.txt
    print "$deck $side exit $?"
  done
  cmp $here/runs/$deck.base.stdout.json $here/runs/$deck.$name.stdout.json && print "$deck answers equal, sha1 $(shasum < $here/runs/$deck.$name.stdout.json)"
done
