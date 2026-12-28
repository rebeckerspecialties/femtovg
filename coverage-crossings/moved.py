#!/usr/bin/env python3
"""moved.py OUT: per moved frame, the pixels that differ between m and cx, against Chromium and the area estimate."""
import sys, os, numpy as np
from PIL import Image
out = sys.argv[1]
def load(p):
    return np.asarray(Image.open(p).convert('RGBA')).astype(np.int32) if os.path.exists(p) else None
rows = []
for line in open(os.path.join(out, 'moved.txt')):
    kf = line.strip()
    m, c = load(f'{out}/frames/m/{kf}.png'), load(f'{out}/frames/cx/{kf}.png')
    if m is None or c is None: continue
    moved = np.abs(m - c).max(axis=2) > 0
    rec = [kf, int(moved.sum())]
    for ref in ['self', 'area', 'chromium']:
        r = load(f'{out}/refs/{ref}/{kf}.png')
        if r is None: rec += ['-'] * 4; continue
        dm = np.abs(m - r).max(axis=2)[moved]; dc = np.abs(c - r).max(axis=2)[moved]
        rec += [int((dc < dm).sum()), int((dc > dm).sum()), round(float(dm.mean()), 1), round(float(dc.mean()), 1)]
    rows.append(rec)
print('| frame | moved px | self: nearer | farther | before | after | area: nearer | farther | before | after | Chromium: nearer | farther | before | after |')
print('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
for r in rows:
    print('| ' + ' | '.join(str(x) for x in r) + ' |')
