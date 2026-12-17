"""Thin concave slivers at random sub-pixel positions, drawn 1:1 by two builds; each build's pixels scored
against the exact coverage (64x64 samples a pixel), unrounded."""
import numpy as np, subprocess, sys, os
from PIL import Image
rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 7)
S = 256
polys = []
for _ in range(220):
    # A chevron: two thin arms meeting at an angle (concave), arm width 0.4..1.6 px.
    cx, cy = rng.uniform(12, S - 12, 2)
    L = rng.uniform(4, 10); w = rng.uniform(0.4, 1.6); a0 = rng.uniform(0, 2 * np.pi); da = rng.uniform(0.5, 1.4)
    d1 = np.array([np.cos(a0), np.sin(a0)]); d2 = np.array([np.cos(a0 + da), np.sin(a0 + da)])
    n1 = np.array([-d1[1], d1[0]]) * w / 2; n2 = np.array([-d2[1], d2[0]]) * w / 2
    c = np.array([cx, cy])
    pts = [c + n1, c + d1 * L + n1, c + d1 * L - n1, c - n2 * 0 - n1, c - n2, c + d2 * L - n2, c + d2 * L + n2, c + n2]
    polys.append(np.array(pts))
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{S}" height="{S}" viewBox="0 0 {S} {S}">',
       f'<rect width="{S}" height="{S}" fill="white"/>']
for p in polys:
    d = 'M' + ' L'.join(f'{x:.4f},{y:.4f}' for x, y in p) + ' Z'
    svg.append(f'<path d="{d}" fill="black"/>')
svg.append('</svg>')
open('probe.svg', 'w').write('\n'.join(svg))
# Exact coverage: 64x64 samples a pixel, nonzero rule per polygon, union over polygons.
N = 64
off = (np.arange(N) + 0.5) / N
cov = np.zeros((S, S))
for p in polys:
    x0, y0 = np.floor(p.min(0)).astype(int); x1, y1 = np.ceil(p.max(0)).astype(int)
    xs = (np.arange(x0, x1)[:, None] + off[None, :]).ravel(); ys = (np.arange(y0, y1)[:, None] + off[None, :]).ravel()
    X, Y = np.meshgrid(xs, ys)
    wind = np.zeros(X.shape, int)
    for i in range(len(p)):
        (ax, ay), (bx, by) = p[i], p[(i + 1) % len(p)]
        up = (ay <= Y) & (by > Y); dn = (ay > Y) & (by <= Y)
        t = (Y - ay) / np.where(by != ay, by - ay, 1); xi = ax + t * (bx - ax)
        right = xi > X
        wind += np.where(up & right, 1, 0) - np.where(dn & right, 1, 0)
    inside = (wind != 0).astype(float)
    blk = inside.reshape(y1 - y0, N, x1 - x0, N).mean(axis=(1, 3))
    region = cov[y0:y1, x0:x1]
    cov[y0:y1, x0:x1] = 1 - (1 - region) * (1 - blk)  # slivers rarely overlap; independent union
ideal = 255.0 * (1 - cov)
np.save('ideal.npy', ideal)
builds = sys.argv[2:] or ['x', 'c']
out = {}
for b in builds:
    exe = os.path.expanduser(f'~/src/femtovg-wt/runs/p48x/builds/{b}/svg-harness')
    subprocess.run([exe, 'render', '--frame', f'{S}x{S}', '--box', f'{S}@0,0', 'probe.svg', f'{b}.png'], check=True,
                   capture_output=True)
    out[b] = np.asarray(Image.open(f'{b}.png').convert('L')).astype(float)
a, c = out[builds[0]], out[builds[1]]
moved = a != c
ea, ec = np.abs(a - ideal), np.abs(c - ideal)
print(f'pixels with ink {int((cov > 0).sum())}; moved {int(moved.sum())}, by up to {int(np.abs(a - c).max())}')
print(f'on moved pixels: {builds[1]} nearer the exact area {int((ec < ea)[moved].sum())}, farther {int((ec > ea)[moved].sum())}')
print(f'mean |error| /255 over inked pixels: {builds[0]} {ea[cov > 0].mean():.3f}, {builds[1]} {ec[cov > 0].mean():.3f}; '
      f'mean signed (build - exact): {builds[0]} {(a - ideal)[cov > 0].mean():+.3f}, {builds[1]} {(c - ideal)[cov > 0].mean():+.3f}')
