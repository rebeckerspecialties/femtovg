#!/usr/bin/env python3
"""text_cycle.py LIST OUT.csv BEFORE AFTER [MODE...]

Every file of LIST through the zoom cycle (1 -> 4 -> 1 -> 1/4 -> 1) on one canvas at 480p and 1080p, with
BEFORE-<mode> and AFTER-<mode> builds; each step against Chromium at that zoom (px beyond 20/255) and against the
same build's frame on a fresh canvas (px that differ). One CSV row per file, framing, mode, build and step."""
import csv, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from common import DIFF_LEVEL, FRAMINGS, Framing, build_binary, delta, load, ref_png
from corpus import resolve
from refs import reference
from zoom import LADDER
import zoom_cycle  # registers p480

listing, out_csv, before, after = sys.argv[1:5]
modes = sys.argv[5:] or ['glyphs', 'shape']
paths = [l.strip() for l in open(listing) if l.strip()]
files = [resolve(p) for p in paths]
work = tempfile.mkdtemp(prefix='tc-', dir=os.path.dirname(os.path.abspath(out_csv)))
zooms = sorted(set(LADDER))
names = {}
for fr in ('p480', 'hd'):
    for z in zooms:
        f = FRAMINGS[fr].with_zoom(z, f'{fr}x{z:g}')
        FRAMINGS[f.name] = f
        names[(fr, z)] = f.name

jobs = [('chromium', f, names[k]) for f in files for k in names]
with ThreadPoolExecutor(6) as pool:
    list(pool.map(lambda j: reference(*j), jobs))


def one(arg):
    f, fr, mode, build = arg
    b = f'{build}-{mode}'
    tag = f'{b}-{fr}-{f["key"]}'
    pre = os.path.join(work, tag)
    args = FRAMINGS[fr].args()
    i = args.index('--zoom')
    del args[i:i + 2]
    r = subprocess.run([build_binary(b), 'ladder', *args, '--zooms', ','.join(f'{z:g}' for z in LADDER), f['path'], pre],
                       capture_output=True, text=True, timeout=1200)
    if r.returncode:
        return [(f['key'], fr, mode, build, -1, 0, -1, -1)]
    fresh = {}
    for z in zooms:
        p = f'{pre}.fresh{z:g}.png'
        subprocess.run([build_binary(b), 'render', *FRAMINGS[names[(fr, z)]].args(), f['path'], p],
                       capture_output=True, timeout=600)
        fresh[z] = load(p)
        os.remove(p)
    rows = []
    for s, z in enumerate(LADDER):
        p = f'{pre}.{s:02}.png'
        a = load(p)
        os.remove(p)
        rp = ref_png('chromium', f['key'], names[(fr, z)])
        vs_ref = int((delta(a, load(rp)) > DIFF_LEVEL).sum()) if os.path.exists(rp) else -1
        rows.append((f['key'], fr, mode, build, s, z, vs_ref, int((delta(a, fresh[z]) > 0).sum())))
    return rows


tasks = [(f, fr, mode, build) for f in files for fr in ('p480', 'hd') for mode in modes for build in (before, after)]
with ThreadPoolExecutor(6) as pool, open(out_csv, 'w') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(('key', 'framing', 'mode', 'build', 'step', 'zoom', 'px_vs_chromium', 'px_vs_fresh'))
    for n, rows in enumerate(pool.map(one, tasks), 1):
        w.writerows(rows)
        if n % 40 == 0:
            print(f'{n}/{len(tasks)}', flush=True)
os.rmdir(work)
