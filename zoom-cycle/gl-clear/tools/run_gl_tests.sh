#!/bin/sh
# Runs femtovg's Linux EGL GL tests on Mesa llvmpipe, with and without the GL clear fix.
set -e
apt-get update -qq && apt-get install -y -qq libegl1 libegl-mesa0 libgl1-mesa-dri libgl1 libfontconfig-dev libxkbcommon-dev libwayland-dev >/dev/null
rm -rf /work && cp -r /src /work && cd /work
export CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0 FEMTOVG_REQUIRE_GPU=gl
echo "== with the fix"
cargo test -q --test clear_rect_gl --test lazy_programs_gl --test create_image_gl -- --nocapture 2>&1 | grep -E "^test |test result|panicked|assert|left|right|skipping" || true
echo "== without the fix"
sed -i '/let color = color.premultiplied();/d' src/renderer/opengl.rs
cargo test -q --test clear_rect_gl -- --nocapture 2>&1 | grep -E "^test |test result|panicked|assert|left|right|skipping" || true
