#!/usr/bin/env python3
"""#350 zoom cycle: Chromium Canvas 2D references for the probe scene, then the five-column animation and counts."""
import os, sys
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
import numpy as np
from PIL import Image, ImageDraw
from common import FRAMINGS, Framing, chromium, delta, load
from refs import shoot_chromium
from sheet import font, heat, picture
from zoom import LADDER

HERE = os.path.dirname(os.path.abspath(__file__))
FR = {'p480': (854, 480), 'hd': (1920, 1080)}

PAGE = '''<!doctype html><body style="margin:0;background:#fff"><canvas id=c width={w} height={h}></canvas><script>
const c=document.getElementById('c').getContext('2d');c.fillStyle='#fff';c.fillRect(0,0,{w},{h});
const fit={h}/400, bx=({w}-{h})/2, by=0, px=bx+200*fit, py=by+200*fit, z={z};
c.translate(px,py);c.scale(z,z);c.translate(-px,-py);c.translate(bx,by);c.scale(fit,fit);
function g(mid){{const q=c.createLinearGradient(0,0,400,0);q.addColorStop(0,'rgb(30,30,220)');
 try{{q.addColorStop(mid,'rgb(30,220,30)')}}catch(e){{}} q.addColorStop(1,'rgb(220,30,30)');return q}}
c.fillStyle=g(0.5);c.fillRect(0,60,400,80);c.fillStyle=g(NaN);c.fillRect(0,160,400,80);
</script>'''


def refs():
    out = os.path.join(HERE, 'chromium')
    os.makedirs(out, exist_ok=True)
    for name, (w, h) in FR.items():
        FRAMINGS[name] = Framing(name, frame=(w, h))
        for z in sorted(set(LADDER)):
            png = os.path.join(out, f'{name}-{z:g}.png')
            if os.path.exists(png):
                continue
            html = os.path.join(out, f'{name}-{z:g}.html')
            open(html, 'w').write(PAGE.format(w=w, h=h, z=z))
            shoot_chromium(html, png, name, ['--disable-gpu'])
            im = Image.open(png).convert('RGB')
            im.crop((0, 0, w, h)).save(png)


def main():
    refs()
    rows = []
    for name, (w, h) in FR.items():
        fit = h / 400
        bx = (w - h) / 2
        px, py = bx + 200 * fit, 200 * fit
        box = (int(px - 100), int(py - 55), 200, 110)
        frames = []
        for i, z in enumerate(LADDER):
            a = load(f'{HERE}/before/{name}-step{i:02}.png')
            b = load(f'{HERE}/after/{name}-step{i:02}.png')
            r = load(f'{HERE}/chromium/{name}-{z:g}.png')
            fa = load(f'{HERE}/after/{name}-fresh{z:g}.png')
            da, db = delta(a, r), delta(b, r)
            # The B bar's band only (scene y 160..240), where the NaN gradient is drawn.
            y0, y1 = int(py + (160 - 200) * fit * z) + 2, int(py + (240 - 200) * fit * z) - 2
            y0, y1 = max(0, y0), min(h, y1)
            band = lambda d: int((d[y0:y1] > 20).sum())
            rows.append((name, i, z, int((da > 20).sum()), int((db > 20).sum()), band(da), band(db),
                         int((delta(b, fa) > 0).sum())))
            im = Image.new('RGB', (5 * 410 + 10, 2 * 110 + 70), '#f7f7f7')
            dr = ImageDraw.Draw(im)
            dr.text((10, 6), f'#350 NaN stop offset · {w} × {h} · zoom {z:g}× (step {i + 1}/21: in, out, in) · '
                    f'2× crops at the NaN bar\'s centre · whole frame >20/255: {rows[-1][3]} to {rows[-1][4]} px',
                    font=font(14), fill='#222')
            for j, lab in enumerate(('Before (cbc175e8)', 'After (master 0c4f0c34)', 'Chromium Canvas 2D',
                                     'Before vs Chromium', 'After vs Chromium')):
                dr.text((10 + j * 410, 30), lab, font=font(13), fill='#333')
            for j, p in enumerate([picture(a, box, 2, 1), picture(b, box, 2, 1), picture(r, box, 2, 1),
                                   heat(da, box, 2, 1, False), heat(db, box, 2, 1, False)]):
                im.paste(p, (10 + j * 410, 50))
            frames.append(im)
        dur = [900 if z in (0.25, 1, 4) else 450 for z in LADDER]
        frames[0].save(f'{HERE}/nan350-{name}.gif', save_all=True, append_images=frames[1:], duration=dur, loop=0,
                       optimize=True)
        frames[0].save(f'{HERE}/nan350-{name}-still.png')
    print('| framing | step | zoom | whole frame before → after | NaN bar band before → after | after vs fresh |')
    print('|---|---:|---:|---:|---:|---:|')
    for r in rows:
        print(f'| {r[0]} | {r[1]} | {r[2]:g} | {r[3]} → {r[4]} | {r[5]} → {r[6]} | {r[7]} |')


if __name__ == '__main__':
    main()
