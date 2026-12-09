#!/bin/zsh
# run.sh BUILD WORKLOAD PASSES TAG : one pinned run; appends instructions/cycles/footprint to totals.csv
b=$1 w=$2 p=$3 tag=$4
bin=$HOME/src/femtovg-wt/runs/zc/builds/$b/svg-harness
case $w in
  static) list=$HOME/src/femtovg-wt/runs/zc/text-list.txt; zooms=1 ;;
  zoom)   list=/Users/matt/src/femtovg-wt/runs/perf426/final/zoomset.txt; zooms=$(cat zooms.txt) ;;
esac
out=frames-$b-$w-$p-$tag.csv
/usr/bin/time -l /usr/sbin/taskpolicy -c background $bin soak --text glyphs --frame 1920x1080 --box 1080@420,0 --passes $p --zooms $zooms $list $out 2> time-$b-$w-$p-$tag.txt >/dev/null
ins=$(grep "instructions retired" time-$b-$w-$p-$tag.txt | awk '{print $1}')
cyc=$(grep "cycles elapsed" time-$b-$w-$p-$tag.txt | awk '{print $1}')
pk=$(grep "peak memory footprint" time-$b-$w-$p-$tag.txt | awk '{print $1}')
echo "$b,$w,$p,$tag,$ins,$cyc,$pk" >> totals.csv
