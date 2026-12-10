"""sheet.py: five-column zoom-cycle animation (before | after | Chromium | before vs Chromium | after vs Chromium)
for clear_zoom frames, per framing, with per-step counts of pixels > 20/255 off. Writes out/<framing>.gif, still, csv."""
import csv, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

LADDER = [1, 1.25, 1.5, 1.75, 2, 3, 4, 3, 2, 1.75, 1.5, 1.25, 1, 0.75, 0.5, 0.33, 0.25, 0.33, 0.5, 0.75, 1]
here = os.path.dirname(os.path.abspath(__file__))
fr = os.path.join(here, 'frames')
out = os.path.join(here, 'out')
os.makedirs(out, exist_ok=True)
font = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 15)


def load(b, name):
    return np.asarray(Image.open(f'{fr}/{b}/{name}.png').convert('RGB')).astype(int)


def heat(d, shrink):
    h, w = d.shape[0] // shrink * shrink, d.shape[1] // shrink * shrink
    d = d[:h, :w].reshape(h // shrink, shrink, w // shrink, shrink).max(axis=(1, 3))
    o = np.full(d.shape + (3,), 255, np.uint8)
    o[d > 0] = [255, 160, 0]
    o[d > 20] = [255, 0, 0]
    return Image.fromarray(o)


rows = []
for framing, shrink in (('p480', 2), ('hd', 4)):
    frames = []
    for step, zoom in enumerate(LADDER):
        name = f'{framing}-{step:02}'
        b, a, c = load('before', name), load('after', name), load('chromium', name)
        db, da = np.abs(b - c).max(axis=2), np.abs(a - c).max(axis=2)
        nb, na = int((db > 20).sum()), int((da > 20).sum())
        rows.append([framing, step, zoom, nb, na, int((da > 0).sum())])
        h, w = b.shape[:2]
        pw, ph = w // shrink, h // shrink
        panels = [Image.fromarray(x.astype(np.uint8)).resize((pw, ph), Image.BOX) for x in (b, a, c)]
        panels += [heat(db, shrink), heat(da, shrink)]
        labels = ['before (master, GL)', 'after (GL)', 'Chromium', f'before vs Chromium: {nb} px > 20',
                  f'after vs Chromium: {na} px > 20']
        sheet = Image.new('RGB', (5 * pw + 4 * 6, ph + 44), 'white')
        d = ImageDraw.Draw(sheet)
        d.text((4, 2), f'{framing} {w}x{h}, zoom {zoom} (step {step + 1}/21, in 1->4, out ->1/4, in ->1)', fill='black',
               font=font)
        for i, (p, l) in enumerate(zip(panels, labels)):
            sheet.paste(p, (i * (pw + 6), 40))
            d.text((i * (pw + 6) + 2, 21), l, fill='black', font=font)
        frames.append(sheet)
    frames[0].save(f'{out}/clear-zoom-{framing}.gif', save_all=True, append_images=frames[1:], duration=600, loop=0)
    frames[0].save(f'{out}/clear-zoom-{framing}-still.png')
with open(f'{out}/clear-zoom.csv', 'w', newline='') as f:
    csv.writer(f).writerows([['framing', 'step', 'zoom', 'before_px_gt20', 'after_px_gt20', 'after_px_any']] + rows)
for fr_ in ('p480', 'hd'):
    sel = [r for r in rows if r[0] == fr_]
    print(fr_, 'before >20:', min(r[3] for r in sel), '-', max(r[3] for r in sel),
          '| after >20:', min(r[4] for r in sel), '-', max(r[4] for r in sel),
          '| after any:', min(r[5] for r in sel), '-', max(r[5] for r in sel))
