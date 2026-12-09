#!/usr/bin/env python3
"""resvg#1148 zoom cycle: resvg before (d950e16b^, 0.50) and after (main, 0.51) on the exact document page.py hands
the browsers (the framed <svg>), at 480p and 1080p through 1 -> 4 -> 1 -> 1/4 -> 1, against Chromium, Firefox and
WebKit."""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/runs/zc'))
import numpy as np
from PIL import Image, ImageDraw
from common import DIFF_LEVEL, FRAMINGS, Framing, delta, load, ref_label, ref_png
from corpus import resolve
from page import page
from refs import reference
from sheet import font, heat, picture
from zoom import LADDER
from zoom_cycle import pivot_for

HERE = os.path.dirname(os.path.abspath(__file__))
FRAMINGS['p480'] = Framing('p480', frame=(854, 480), box=(480, 187, 0))
CASES = [('radius 15 0, region clears the shape', 'morphology-zero-radius-axis', (105, 100)),
         ('WPT erode horizontal only', 'morphology-erode-horizontal-only', (105, 100)),
         ('WPT erode vertical only', 'morphology-erode-vertical-only', (120, 85))]
BROWSERS = ['chromium', 'firefox', 'webkit']


def resvg(binary, f, fr, out):
    if os.path.exists(out):
        return out
    html = page(f['path'], FRAMINGS[fr])
    svg = re.sub(r'<html:[^>]*/>', '', html[html.index('<svg'):])
    doc = out[:-4] + '.svg'
    open(doc, 'w').write(svg)
    subprocess.run([binary, doc, out], check=True, capture_output=True)
    im = Image.open(out).convert('RGBA')
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
    Image.alpha_composite(bg, im).convert('RGB').save(out)
    return out


def main():
    rows, work = [], os.path.join(HERE, 'work')
    os.makedirs(work, exist_ok=True)
    for framing in ('p480', 'hd'):
        cases = []
        for label, name, focus in CASES:
            f = resolve(os.path.join(HERE, 'svg', name + '.svg'))
            pv = pivot_for(f['path'], framing, focus)
            names = {}
            for z in sorted(set(LADDER)):
                fr = Framing(f'{framing}r{name}x{z:g}', FRAMINGS[framing].frame, FRAMINGS[framing].box, z, pv)
                FRAMINGS[fr.name] = fr
                names[z] = fr.name
            cases.append((label, f, pv, names))
        jobs = [(b, f, names[z]) for _, f, _, names in cases for z in names for b in BROWSERS]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda j: reference(*j), jobs))
        frames = []
        for i, z in enumerate(LADDER):
            im = Image.new('RGB', (5 * 410 + 10, len(cases) * 244 + 60), '#f7f7f7')
            dr = ImageDraw.Draw(im)
            fw, fh = FRAMINGS[framing].frame
            dr.text((10, 6), f'resvg#1148 feMorphology one-axis radius · {fw} × {fh} · zoom {z:g}× '
                    f'(step {i + 1}/21: in, out, in) · 2× crops', font=font(15), fill='#222')
            for j, lab in enumerate(('resvg 0.50 (before #1255)', 'resvg main (0.51)', 'Chromium',
                                     'Before vs Chromium', 'After vs Chromium')):
                dr.text((10 + j * 410, 32), lab, font=font(13), fill='#333')
            y = 52
            for label, f, pv, names in cases:
                fr = names[z]
                a = load(resvg(os.path.join(HERE, 'resvg-before'), f, fr, f'{work}/before-{fr}.png'))
                b = load(resvg(os.path.join(HERE, 'resvg-after'), f, fr, f'{work}/after-{fr}.png'))
                refs = {br: load(ref_png(br, f['key'], fr)) for br in BROWSERS if os.path.exists(ref_png(br, f['key'], fr))}
                row = [framing, label, i, z]
                for br in BROWSERS:
                    r = refs.get(br)
                    row += [int((delta(a, r) > DIFF_LEVEL).sum()), int((delta(b, r) > DIFF_LEVEL).sum())] if r is not None else ['-', '-']
                rows.append(row)
                box = (int(pv[0] - 100), int(pv[1] - 55), 200, 110)
                r = refs['chromium']
                dr.text((10, y), f'{label} · whole frame >20/255 vs Chromium {row[4]} to {row[5]} px, '
                        f'Firefox {row[6]} to {row[7]}, WebKit {row[8]} to {row[9]}', font=font(12), fill='#222')
                for j, p in enumerate([picture(a, box, 2, 1), picture(b, box, 2, 1), picture(r, box, 2, 1),
                                       heat(delta(a, r), box, 2, 1, False), heat(delta(b, r), box, 2, 1, False)]):
                    im.paste(p, (10 + j * 410, y + 18))
                y += 244
            frames.append(im)
        dur = [900 if z in (0.25, 1, 4) else 450 for z in LADDER]
        frames[0].save(f'{HERE}/r1148-{framing}.gif', save_all=True, append_images=frames[1:], duration=dur, loop=0,
                       optimize=True)
        frames[0].save(f'{HERE}/r1148-{framing}-still.png')
    print('| framing | case | step | zoom | Chromium before → after | Firefox | WebKit |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for r in rows:
        print(f'| {r[0]} | {r[1]} | {r[2]} | {r[3]:g} | {r[4]} → {r[5]} | {r[6]} → {r[7]} | {r[8]} → {r[9]} |')


if __name__ == '__main__':
    main()
