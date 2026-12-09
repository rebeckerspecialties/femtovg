#!/bin/zsh
# rec.sh BUILD TAG : one CPU Counters recording of the zoom workload (2 passes), pinned to the efficiency cores;
# exports the counters table, aggregates, and deletes the trace.
b=$1 tag=$2
bin=$HOME/src/femtovg-wt/runs/zc/builds/$b/svg-harness
tr=rec-$b-$tag.trace
xcrun xctrace record --template pmc/femtovg-events.tracetemplate --output $tr --launch -- \
  /usr/sbin/taskpolicy -c background $bin soak --text glyphs --frame 1920x1080 --box 1080@420,0 --passes 2 \
  --zooms $(cat zooms.txt) /Users/matt/src/femtovg-wt/runs/perf426/final/zoomset.txt /dev/null >/dev/null 2>&1
xcrun xctrace export --input $tr --xpath '/trace-toc/run[1]/data/table[@schema="counters-profile"]' --output rec-$b-$tag.xml >/dev/null 2>&1
python3 pmc/pmc_agg.py rec-$b-$tag.xml taskpolicy 'draw_glyph_run|render_atlas|draw_glyph_quads|draw_glyph_commands|PendingMask' > agg-$b-$tag.txt 2>&1
rm -rf $tr rec-$b-$tag.xml
ls $TMPDIR/instruments*.ktrace 2>/dev/null | xargs rm -f
