#!/usr/bin/env python3
"""zoom_cycle.py SPEC.json OUTDIR

A zoom gesture in, out and in again (1 -> 4 -> 1 -> 1/4 -> 1) on one canvas per build, at 480p (854 x 480) and
1080p (1920 x 1080), as an animation of before | after | browser | before vs browser | after vs browser, pivoted on
each case's feature so it stays in the crop. Every step is also scored on the whole frame against each listed
browser, and each build's step is compared with a fresh canvas at that zoom (state carried between frames).

SPEC: {"title": str, "before": BUILD, "after": BUILD, "refs": ["chromium", ...] (first one is shown),
       "framings": ["p480", "hd"], "zooms": [...] (optional),
       "cases": [{"label": str, "file": KEY-or-path, "focus": [x, y] in the SVG's user units,
                  "crop": [w, h] frame pixels (optional)}]}
Writes OUTDIR/<name>-<framing>.gif/.webp/-still.png and OUTDIR/<name>.csv.
"""
import csv, json, os, re, sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
import numpy as np
from PIL import Image, ImageDraw

from common import DIFF_LEVEL, FRAMINGS, Framing, delta, frame_image, load, ref_label, ref_png
from corpus import resolve
from refs import reference
from sheet import font, heat, picture
from zoom import LADDER, ladder

FRAMINGS['p480'] = Framing('p480', frame=(854, 480), box=(480, 187, 0))
MAG = {'p480': 2, 'hd': 2}
CROP = {'p480': (200, 110), 'hd': (200, 110)}


def svg_size(path):
    t = open(path, encoding='utf-8', errors='replace').read()
    attrs = re.search(r'<svg\b([^>]*)>', t).group(1)
    vb = re.search(r'viewBox="([^"]*)"', attrs)
    vbv = [float(v) for v in vb.group(1).replace(',', ' ').split()] if vb else None
    def num(n):
        m = re.search(rf'\b{n}="\s*([\d.]+)\s*(%?)', attrs)
        if not m:
            return None
        if m.group(2):
            return float(m.group(1)) / 100 * ((vbv[2] if n == 'width' else vbv[3]) if vbv else 100)
        return float(m.group(1))
    w, h = num('width'), num('height')
    if w is None and h is None:
        w, h = (vbv[2], vbv[3]) if vbv else (100, 100)
    elif w is None:
        w = h * vbv[2] / vbv[3]
    elif h is None:
        h = w * vbv[3] / vbv[2]
    return w, h, vbv


def pivot_for(path, framing, focus):
    """Frame coordinates of a point in the SVG's user units, placed as page.py places the viewport (xMidYMid meet
    viewBox inside a viewport fitted to the box at its top-left corner)."""
    w, h, vb = svg_size(path)
    (box, bx, by) = FRAMINGS[framing].box
    fit = box / max(w, h)
    vw, vh = w * fit, h * fit
    if vb:
        s = min(vw / vb[2], vh / vb[3])
        ox, oy = bx + (vw - vb[2] * s) / 2 - vb[0] * s, by + (vh - vb[3] * s) / 2 - vb[1] * s
    else:
        s, ox, oy = fit, bx, by
    return ox + focus[0] * s, oy + focus[1] * s


def main():
    spec = json.load(open(sys.argv[1]))
    dest = sys.argv[2]
    os.makedirs(dest, exist_ok=True)
    name = os.path.splitext(os.path.basename(sys.argv[1]))[0]
    zooms = spec.get('zooms', LADDER)
    refs_list = spec.get('refs', ['chromium'])
    shown = refs_list[0]
    work = os.path.join(dest, 'work')
    os.makedirs(work, exist_ok=True)
    stats = []
    for framing in spec.get('framings', ['p480', 'hd']):
        cases = []
        for ci, c in enumerate(spec['cases']):
            f = resolve(c['file'])
            pivot = pivot_for(f['path'], framing, c['focus'])
            base = Framing(f'{framing}c{name}{ci}', FRAMINGS[framing].frame, FRAMINGS[framing].box, 1.0, pivot)
            names = {}
            for z in sorted(set(zooms)):
                fr = base.with_zoom(z, f'{base.name}x{z:g}')
                FRAMINGS[fr.name] = fr
                names[z] = fr.name
            cw, ch = c.get('crop', CROP[framing])
            box = (int(round(pivot[0] - cw / 2)), int(round(pivot[1] - ch / 2)), cw, ch)
            cases.append((c, f, base, names, box))

        jobs = [(b, f, names[z]) for _, f, _, names, _ in cases for z in names for b in refs_list]
        with ThreadPoolExecutor(6) as pool:
            for (b, f, fr), st in zip(jobs, pool.map(lambda j: reference(*j), jobs)):
                if st not in ('made', 'kept'):
                    print(f'warning: {b} {f["key"]} {fr}: {st}', file=sys.stderr)

        panels = []
        for c, f, base, names, box in cases:
            steps = {}
            for build in ('before', 'after'):
                steps[build] = [load(p) for p in ladder(spec[build], f, base, zooms,
                                                        os.path.join(work, f'{base.name}-{build}'))]
            fresh = {(build, z): frame_image(spec[build], f, names[z]) for build in ('before', 'after')
                     for z in names}
            refs = {(b, z): load(ref_png(b, f['key'], names[z])) for b in refs_list for z in names
                    if os.path.exists(ref_png(b, f['key'], names[z]))}
            panels.append((c, f, box, steps, fresh, refs, names))

        frames = []
        col_w = max(p[2][2] for p in panels) * MAG[framing]
        gap, pad = 10, 10
        heights = [p[2][3] * MAG[framing] + 24 for p in panels]
        for i, z in enumerate(zooms):
            im = Image.new('RGB', (5 * (col_w + gap) + 2 * pad - gap, sum(heights) + 64), '#f7f7f7')
            dr = ImageDraw.Draw(im)
            fw, fh = FRAMINGS[framing].frame
            dr.text((pad, 6), f'{spec["title"]} · {fw} × {fh} · zoom {z:g}× (step {i + 1}/{len(zooms)}: '
                    f'in, out, in) · {MAG[framing]}× crops', font=font(15), fill='#222')
            for j, lab in enumerate(('Before', 'After', ref_label(shown), f'Before vs {shown}',
                                     f'After vs {shown}')):
                dr.text((pad + j * (col_w + gap), 32), lab, font=font(13), fill='#333')
            y = 52
            for c, f, box, steps, fresh, refs, names in panels:
                a, b = steps['before'][i], steps['after'][i]
                row = {'framing': framing, 'step': i, 'zoom': z, 'case': c['label']}
                for br in refs_list:
                    r = refs.get((br, z))
                    if r is None:
                        continue
                    for build, img in (('before', a), ('after', b)):
                        d = delta(img, r)
                        row[f'{build}_{br}_px'] = int((d > DIFF_LEVEL).sum())
                        row[f'{build}_{br}_crop_px'] = int((d[box[1]:box[1] + box[3], box[0]:box[0] + box[2]]
                                                            > DIFF_LEVEL).sum())
                for build, img in (('before', a), ('after', b)):
                    row[f'{build}_vs_fresh_px'] = int((delta(img, fresh[(build, z)]) > 0).sum())
                stats.append(row)
                r = refs.get((shown, z))
                dr.text((pad, y), f'{c["label"]} · whole frame >20/255 vs {shown}: '
                        f'{row.get(f"before_{shown}_px", "-")} to {row.get(f"after_{shown}_px", "-")} px',
                        font=font(12), fill='#222')
                pics = [picture(a, box, MAG[framing], 1), picture(b, box, MAG[framing], 1)]
                if r is not None:
                    pics += [picture(r, box, MAG[framing], 1), heat(delta(a, r), box, MAG[framing], 1, False),
                             heat(delta(b, r), box, MAG[framing], 1, False)]
                for j, p in enumerate(pics):
                    im.paste(p, (pad + j * (col_w + gap), y + 18))
                y += box[3] * MAG[framing] + 24
            frames.append(im)
        dur = [900 if z in (0.25, 1, 4) and (i == 0 or zooms[i - 1] != z) else 450 for i, z in enumerate(zooms)]
        out = os.path.join(dest, f'{name}-{framing}')
        frames[0].save(out + '.gif', save_all=True, append_images=frames[1:], duration=dur, loop=0, optimize=True)
        frames[0].save(out + '.webp', save_all=True, append_images=frames[1:], duration=dur, loop=0, lossless=True,
                       method=4)
        frames[0].save(out + '-still.png')
    keys = sorted({k for r in stats for k in r}, key=lambda k: (k not in ('framing', 'step', 'zoom', 'case'), k))
    with open(os.path.join(dest, f'{name}.csv'), 'w') as fh:
        w = csv.DictWriter(fh, keys, lineterminator='\n')
        w.writeheader()
        w.writerows(stats)
    summarize(stats, refs_list)


def summarize(stats, refs_list):
    """Per framing and case: the before -> after change against each browser at every distinct zoom."""
    from collections import defaultdict
    g = defaultdict(list)
    for r in stats:
        g[(r['framing'], r['case'])].append(r)
    for (fr, case), rows in g.items():
        print(f'\n### {case} · {fr}')
        print('| step | zoom | ' + ' | '.join(f'{b} before to after' for b in refs_list) + ' | after vs fresh |')
        print('|' + '---:|' * (3 + len(refs_list)))
        for r in rows:
            cells = [f'{r.get(f"before_{b}_px", "-")} to {r.get(f"after_{b}_px", "-")}' for b in refs_list]
            print(f'| {r["step"]} | {r["zoom"]:g} | ' + ' | '.join(cells) + f' | {r["after_vs_fresh_px"]} |')


if __name__ == '__main__':
    main()
