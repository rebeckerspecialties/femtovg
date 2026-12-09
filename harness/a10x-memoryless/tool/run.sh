#!/bin/zsh
# Launches the fvg-dev app on a device with FVG_* settings, waits for done-TAG.txt and fetches TAG's outputs.
# usage: run.sh atv10|a14|a12 TAG [NAME=VALUE ...]   outputs -> runs/a10x-memoryless/<dev>/
typeset -A UDID; UDID=(atv10 4ea8fd2afc064771099439023bf48723efa66ba0 a14 00008101-000A044A3C28801E a12 00008020-001C292A2190003A)
D=$1; TAG=$2; shift 2
OUT=/Users/matt/src/femtovg-wt/runs/a10x-memoryless/$D; mkdir -p $OUT
if [[ $D == atv* ]]; then B=co.rbckr.femtovgpmu.mlabtv; SRC=Library/Caches; else B=co.rbckr.femtovgpmu.mlab; SRC=Documents; fi
ENVS=(DEVICECTL_CHILD_FVG_TAG=$TAG DEVICECTL_CHILD_FVG_EXIT=1)
for kv in "$@"; do ENVS+=(DEVICECTL_CHILD_$kv); done
fetch() { xcrun devicectl device copy from --device ${UDID[$D]} --domain-type appDataContainer --domain-identifier $B \
  --source $SRC/$1 --destination $OUT/$1 >/dev/null 2>&1; }
for i in $(seq 1 30); do
  r=$(env $ENVS xcrun devicectl device process launch --terminate-existing --device ${UDID[$D]} $B 2>&1)
  echo "$r" | grep -q "Launched application" && break
  echo "launch failed ($i): $(echo "$r" | grep -iE 'error|asleep|locked' | head -2)" >&2; sleep 60
done
T0=$(date +%s)
rm -f $OUT/done-$TAG.txt; [ -n "$(ls $OUT/*-$TAG.*(N) 2>/dev/null)" ] && { echo "tag $TAG used already"; }
until fetch done-$TAG.txt && [ -s $OUT/done-$TAG.txt ]; do sleep ${POLL:-10}; [ $(( $(date +%s)-T0 )) -gt ${TMAX:-7200} ] && { echo "timeout"; break; }; done
for f in ab-$TAG.csv ab-$TAG.txt probe-$TAG.txt meta-$TAG.txt corpus-$TAG.csv; do fetch $f; done
echo "$D $TAG: $(cat $OUT/done-$TAG.txt 2>/dev/null) in $(( $(date +%s)-T0 )) s; $(grep thermal $OUT/meta-$TAG.txt 2>/dev/null | tr '\n' ' ')"
