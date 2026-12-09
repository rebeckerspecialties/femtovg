#!/bin/zsh
# run.sh NAME REV : the probe against the library at REV
set -e
name=$1 rev=$2
tree=$HOME/src/femtovg-wt/nanprobe-$name
cd $HOME/src/femtovg
git worktree add -q --detach $tree $rev
cp $HOME/src/femtovg-wt/runs/zc/nan350/zoom_cycle_nan_probe_wgpu.rs $tree/tests/
mkdir -p $HOME/src/femtovg-wt/runs/zc/nan350/$name
cd $tree
touch src/lib.rs
PROBE_OUT=$HOME/src/femtovg-wt/runs/zc/nan350/$name CARGO_TARGET_DIR=$HOME/src/femtovg-wt/target-h CARGO_PROFILE_RELEASE_DEBUG=0 \
  cargo test -q --release --features wgpu --test zoom_cycle_nan_probe_wgpu 2>&1 | tail -5
cd $HOME/src/femtovg && git worktree remove --force $tree
ls $HOME/src/femtovg-wt/runs/zc/nan350/$name | wc -l
