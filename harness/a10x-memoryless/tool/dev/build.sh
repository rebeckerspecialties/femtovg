#!/bin/zsh
# Builds the fvg-dev staticlib for tvOS/iOS from the femtovg checkout rust/Cargo.toml names, then the app.
# usage: build.sh tvos|ios   (app lands in $DD/Build/Products/Release-*/)
set -e
P=${1:-tvos}; H=/Users/matt/src/femtovg-wt/runs/a10x-memoryless/tool/dev; T=/Users/matt/src/femtovg-wt/target-a10x
a=$(df -k /System/Volumes/Data | tail -1 | awk '{print $4}'); [ $a -gt 3145728 ] || { echo "disk low: $((a/1024)) MiB"; exit 1; }
case $P in tvos) RT=aarch64-apple-tvos; SCHEME=FvgDevTV; SDK=appletvos;; ios) RT=aarch64-apple-ios; SCHEME=FvgDev; SDK=iphoneos;; esac
cd $H/rust
CARGO_TARGET_DIR=$T CARGO_PROFILE_RELEASE_DEBUG=0 cargo build --release --lib --target $RT 2>&1 | grep -E "^error" -A8 || true
mkdir -p $H/lib/$P; cp $T/$RT/release/libfvg_dev.a $H/lib/$P/
echo "lib $P: $(stat -f %z $H/lib/$P/libfvg_dev.a) bytes; femtovg $(git -C /Users/matt/src/femtovg-wt/a10x rev-parse --short HEAD) dirty=$(git -C /Users/matt/src/femtovg-wt/a10x diff --stat | tail -1)"
cd $H; xcodegen generate >/dev/null
xcodebuild -project FvgDev.xcodeproj -scheme $SCHEME -configuration Release -sdk $SDK -derivedDataPath $T/dd \
  -allowProvisioningUpdates build 2>&1 | grep -E "error:|BUILD (SUCCEEDED|FAILED)|warning: .*provision" | head -20
