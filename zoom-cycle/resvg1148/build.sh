#!/bin/zsh
set -e
for pair in "before d950e16b^" "after upstream/main"; do
  name=${pair%% *}; rev=${pair#* }
  tree=$HOME/src/femtovg-wt/resvg-$name-1148
  git -C $HOME/src/resvg worktree add -q --detach $tree "$rev"
  (cd $tree && CARGO_TARGET_DIR=$HOME/src/femtovg-wt/target-r cargo build -q --release -p resvg)
  cp $HOME/src/femtovg-wt/target-r/release/resvg $HOME/src/femtovg-wt/runs/zc/r1148/resvg-$name
  git -C $HOME/src/resvg worktree remove --force $tree
done
ls -la $HOME/src/femtovg-wt/runs/zc/r1148/resvg-*
