#!/usr/bin/env python3
"""pairs.py CSV... [--base ARM] : per file and arm, the median over pairs of each (pair, arm) run's median
(frames 1.., frame 0 discarded) of wall / encode / post-encode (wall - encode) ms and encode instructions, and for
every arm against the base arm the median paired % change and its min..max over pairs. Also the per-frame stencil
counters of the arm (from frame 1)."""
import csv, statistics as st, sys
from collections import defaultdict
args = sys.argv[1:]
base = 'backed'
if '--base' in args:
    i = args.index('--base'); base = args[i + 1]; del args[i:i + 2]
runs = defaultdict(lambda: defaultdict(list))
info = {}
for path in args:
    for r in csv.DictReader(open(path)):
        if int(r['frame']) == 0:
            continue
        k = (path, r['pair'], r['arm'], r['file'])
        for m in ('wall_ms', 'encode_ms', 'post_ms', 'enc_instr', 'create_us', 'finish_us', 'begin_us'):
            if m in r: runs[k][m].append(float(r[m]))
        info[(r['arm'], r['file'])] = (r['ml_passes'], r['backed_passes'], r['nostencil_passes'], r['stencils_created'], r['render_passes'])
med = {k: {m: st.median(v) for m, v in d.items()} for k, d in runs.items()}
files = sorted({k[3] for k in med}); arms = sorted({k[2] for k in med}, key=lambda a: (a != base, a))
for f in files:
    print(f'== {f}')
    for a in arms:
        ks = [k for k in med if k[2] == a and k[3] == f]
        line = f'{a:>22}: n={len(ks):2d}'
        for m in ('wall_ms', 'encode_ms', 'post_ms'):
            line += f' {m[:-3]} {st.median(med[k][m] for k in ks):7.3f}'
            if a != base:
                d = []
                for k in ks:
                    b = (k[0], k[1], base, f)
                    if b in med:
                        d.append((med[k][m] - med[b][m]) / med[b][m] * 100)
                if d:
                    line += f' ({st.median(d):+6.1f} % [{min(d):+.1f},{max(d):+.1f}])'
        for m in ('create_us', 'finish_us', 'begin_us'):
            if any(m in med[k] for k in ks):
                line += f' {m[:-3]} {st.median(med[k][m] for k in ks):6.0f}us'
        line += f'  ml/backed/none/created/passes {"/".join(info[(a, f)])}'
        print(line)
