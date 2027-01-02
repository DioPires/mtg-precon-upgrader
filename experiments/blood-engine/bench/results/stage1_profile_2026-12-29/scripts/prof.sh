#!/bin/zsh
# prof.sh BINARY REQUEST OUT : one run of BINARY on REQUEST under `sample` at 1 ms
S=$(cd $(dirname $0) && pwd)
$1 < $2 > /dev/null 2> $3.err &
p=$!
sample $p 30 1 -mayDie -fullPaths -file $3 >/dev/null 2>&1
wait $p
