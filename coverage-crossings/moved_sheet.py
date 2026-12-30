"""moved_sheet.py OUT.png BEFORE AFTER ROW... ; ROW = key@framing[:cx,cy[:w,h[:zoom]]];note
Five columns: before | after (moved pixels outlined red) | Chromium | before vs Chromium | after vs Chromium.
Diff panels: white where equal, orange 1..20/255, red beyond 20, moved pixels outlined blue; the window centres on the
densest moved pixels unless given.
REF=area|self|chromium picks the reference (default chromium)."""
import os
REF = os.environ.get('REF', 'chromium')
REF_NAME = {'chromium': 'Chromium 158', 'area': 'exact area (Chromium at 8x)', 'self': 'exact area of the outline (8x)'}[REF]
import sys, numpy as np
from PIL import Image, ImageDraw, ImageFont
out, A, B, *rows = sys.argv[1:]
F = ImageFont.load_default()
def load(p): return np.asarray(Image.open(p).convert('RGBA')).astype(int)
def diff(img, ref):
    d = np.abs(img - ref)[..., :3].max(axis=2); v = np.full(d.shape + (3,), 255, np.uint8)
    v[(d >= 1) & (d <= 20)] = (255, 165, 0); v[d > 20] = (230, 0, 0); return v
panels_all = []
for row in rows:
    spec, _, note = row.partition(';')
    key, *opt = spec.split(':')
    a, b, r = load(f'frames/{A}/{key}.png'), load(f'frames/{B}/{key}.png'), load(f'refs/{REF}/{key}.png')
    moved = np.abs(a - b)[..., :3].max(axis=2) > 0
    w, h = (int(v) for v in opt[1].split(',')) if len(opt) > 1 else (40, 26)
    z = int(opt[2]) if len(opt) > 2 else 10
    if opt and opt[0]:
        cx, cy = (int(v) for v in opt[0].split(','))
    else:  # the moved pixel with the most moved pixels within the window around it
        ys, xs = np.nonzero(moved)
        best = max(range(len(xs)), key=lambda i: int(((np.abs(xs - xs[i]) <= w // 2) & (np.abs(ys - ys[i]) <= h // 2)).sum()))
        cx, cy = int(xs[best]), int(ys[best])
    x0, y0 = max(0, cx - w // 2), max(0, cy - h // 2)
    sl = (slice(y0, y0 + h), slice(x0, x0 + w))
    def up(rgb):
        return np.repeat(np.repeat(rgb, z, 0), z, 1)
    pa, pb, pr = (up(im[sl][..., :3].astype(np.uint8)) for im in (a, b, r))
    da, db = up(diff(a[sl], r[sl])), up(diff(b[sl], r[sl]))
    pb = Image.fromarray(pb); dr = ImageDraw.Draw(pb)
    for yy, xx in zip(*np.where(moved[sl])):
        dr.rectangle([xx * z, yy * z, xx * z + z - 1, yy * z + z - 1], outline=(255, 0, 0), width=max(1, z // 6))
    diffs = []
    for panel in (da, db):
        im = Image.fromarray(panel); dd = ImageDraw.Draw(im)
        for yy, xx in zip(*np.where(moved[sl])):
            dd.rectangle([xx * z, yy * z, xx * z + z - 1, yy * z + z - 1], outline=(0, 70, 255), width=max(1, z // 6))
        diffs.append(im)
    red = [int((np.abs(im - r)[sl][..., :3].max(axis=2)[moved[sl]] > 20).sum()) for im in (a, b)]
    n = int(moved.sum()); m = int(np.abs(a - b)[..., :3].max())
    title = f'{key.split("__")[-1]}: {n} px moved, by up to {m}/255; window {w}x{h} at {x0},{y0} (x{z}); red among moved pixels shown {red[0]} -> {red[1]}. {note}'
    panels_all.append((title, [Image.fromarray(pa), pb, Image.fromarray(pr), *diffs]))
labels = ['before (#482 + #483)', 'after (this PR), moved pixels outlined', REF_NAME, f'before vs {REF_NAME.split(" (")[0]}', f'after vs {REF_NAME.split(" (")[0]}']
pw = max(p[1][0].width for p in panels_all); ph = [p[1][0].height for p in panels_all]
W = 5 * (pw + 8) + 8; H = sum(h + 40 for h in ph) + 8
sheet = Image.new('RGB', (W, H), 'white'); d = ImageDraw.Draw(sheet); y = 4
for (title, ps), h in zip(panels_all, ph):
    d.text((8, y), title, fill='black', font=F); y += 14
    for i, (p, lab) in enumerate(zip(ps, labels)):
        x = 8 + i * (pw + 8); d.text((x, y), lab, fill=(90, 90, 90), font=F)
        sheet.paste(p, (x, y + 12)); d.rectangle([x - 1, y + 11, x + p.width, y + 12 + p.height], outline=(180, 180, 180))
    y += h + 26
sheet.save(out); print(out, sheet.size)
