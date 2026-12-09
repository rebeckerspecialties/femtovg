#!/usr/bin/env python3
"""#473 zoom cycle: Chromium Canvas 2D reference (each layer an OffscreenCanvas composited in turn, the first one
clipped), then the five-column animation and counts for the stencil-clip runs."""
import os, sys
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
from PIL import Image, ImageDraw
from common import FRAMINGS, Framing, delta, load
from refs import shoot_chromium
from sheet import font, heat, picture
from zoom import LADDER

HERE = os.path.dirname(os.path.abspath(__file__))
FR = {'p480': (854, 480), 'hd': (1920, 1080)}
PAGE = '''<!doctype html><body style="margin:0;background:#fff"><canvas id=c width={w} height={h}></canvas><script>
const W={w},H={h},z={z},fit=H/300,bx=(W-400*fit)/2,px=bx+160*fit,py=150*fit;
const c=document.getElementById('c').getContext('2d');c.fillStyle='#fff';c.fillRect(0,0,W,H);
function layer(draw){{const o=new OffscreenCanvas(W,H),x=o.getContext('2d');
 x.translate(px,py);x.scale(z,z);x.translate(-px,-py);x.translate(bx,0);x.scale(fit,fit);draw(x);c.drawImage(o,0,0)}}
layer(x=>{{x.beginPath();x.rect(40,40,120,220);x.rect(40,40,120,220);x.clip('nonzero');
 x.fillStyle='rgb(255,165,0)';x.fillRect(0,0,400,300)}});
layer(x=>{{x.beginPath();x.rect(20,130,360,40);x.rect(200,20,30,260);x.rect(300,20,30,260);
 x.fillStyle='rgb(20,30,140)';x.fill('nonzero')}});
</script>'''


def refs():
    out = os.path.join(HERE, 'chromium')
    os.makedirs(out, exist_ok=True)
    for name, (w, h) in FR.items():
        FRAMINGS[name] = Framing(name, frame=(w, h))
        for z in sorted(set(LADDER)):
            png = os.path.join(out, f'{name}-{z:g}.png')
            if not os.path.exists(png):
                html = os.path.join(out, f'{name}-{z:g}.html')
                open(html, 'w').write(PAGE.format(w=w, h=h, z=z))
                shoot_chromium(html, png, name, ['--disable-gpu'])
                Image.open(png).convert('RGB').crop((0, 0, w, h)).save(png)


def main():
    refs()
    tag = sys.argv[1] if len(sys.argv) > 1 else 'stencil'
    rows = []
    for name, (w, h) in FR.items():
        fit = h / 300
        px, py = (w - 400 * fit) / 2 + 160 * fit, 150 * fit
        box = (int(px - 100), int(py - 55), 200, 110)
        frames = []
        for i, z in enumerate(LADDER):
            a = load(f'{HERE}/before/{tag}-{name}-step{i:02}.png')
            b = load(f'{HERE}/after/{tag}-{name}-step{i:02}.png')
            r = load(f'{HERE}/chromium/{name}-{z:g}.png')
            fb = load(f'{HERE}/before/{tag}-{name}-fresh{z:g}.png')
            fa = load(f'{HERE}/after/{tag}-{name}-fresh{z:g}.png')
            da, db = delta(a, r), delta(b, r)
            rows.append((name, i, z, int((da > 20).sum()), int((db > 20).sum()), int((delta(a, fb) > 0).sum()),
                         int((delta(b, fa) > 0).sum())))
            im = Image.new('RGB', (5 * 410 + 10, 110 * 2 + 70), '#f7f7f7')
            dr = ImageDraw.Draw(im)
            dr.text((10, 6), f'#473 pooled layer store, stencil clips · {w} × {h} · zoom {z:g}× (step {i + 1}/21: '
                    f'in, out, in) · 2× crops · whole frame >20/255: {rows[-1][3]} to {rows[-1][4]} px',
                    font=font(14), fill='#222')
            for j, lab in enumerate(('Before (master 0c4f0c34)', 'After (#473)', 'Chromium Canvas 2D',
                                     'Before vs Chromium', 'After vs Chromium')):
                dr.text((10 + j * 410, 30), lab, font=font(13), fill='#333')
            for j, p in enumerate([picture(a, box, 2, 1), picture(b, box, 2, 1), picture(r, box, 2, 1),
                                   heat(da, box, 2, 1, False), heat(db, box, 2, 1, False)]):
                im.paste(p, (10 + j * 410, 50))
            frames.append(im)
        dur = [900 if z in (0.25, 1, 4) else 450 for z in LADDER]
        frames[0].save(f'{HERE}/p473-{tag}-{name}.gif', save_all=True, append_images=frames[1:], duration=dur,
                       loop=0, optimize=True)
        frames[0].save(f'{HERE}/p473-{tag}-{name}-still.png')
    print('| framing | step | zoom | whole frame before → after | before vs fresh | after vs fresh |')
    print('|---|---:|---:|---:|---:|---:|')
    for r in rows:
        print(f'| {r[0]} | {r[1]} | {r[2]:g} | {r[3]} → {r[4]} | {r[5]} | {r[6]} |')


if __name__ == '__main__':
    main()
