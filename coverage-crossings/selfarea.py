#!/usr/bin/env python3
"""selfarea.py OUT BUILD: for each moved frame, BUILD rendered at 8x (4x for 1080p) and averaged down: the exact
area of the outline femtovg draws, to judge the moved pixels against (glyph outlines differ from Chromium's)."""
import os, subprocess, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/cx/tools/svg-harness/scripts'))
from common import FRAMINGS
from corpus import select
Image.MAX_IMAGE_PIXELS = None
out, build = sys.argv[1], sys.argv[2]
files = {f['key']: f['path'] for f in select({})}
os.makedirs(f'{out}/refs/self', exist_ok=True)
for line in open(f'{out}/moved.txt'):
    kf = line.strip()
    key, name = kf.split('@')
    dest = f'{out}/refs/self/{kf}.png'
    if os.path.exists(dest):
        continue
    f = FRAMINGS[name]
    s = 4 if f.frame[0] > 1000 else 8
    (w, h), (bs, x, y), (px, py) = f.frame, f.box, f.pivot
    args = ['--frame', f'{w*s}x{h*s}', '--box', f'{bs*s}@{x*s},{y*s}', '--zoom', f'{f.zoom:g}', '--pivot', f'{px*s:g},{py*s:g}']
    big = f'{out}/refs/self/big.png'
    subprocess.run([f'{out}/builds/{build}/svg-harness', 'render', *args, files[key], big], check=True, capture_output=True)
    a = np.asarray(Image.open(big).convert('RGBA')).astype(np.float64)
    a = a.reshape(h, s, w, s, 4).mean(axis=(1, 3))
    Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), 'RGBA').save(dest)
    os.remove(big)
    print(kf, s)
