#!/usr/bin/env python3
"""Paired analysis of the #426 timing runs: per workload, the steady-state instructions and cycles (long run minus
short run, per round), each build against master within its round; peak footprint; per-frame CPU medians from the
soak CSVs (passes after the first); peak graphics memory."""
import csv, glob, statistics as st
from collections import defaultdict

tot = list(csv.DictReader(open('totals.csv')))
runs = {(r['build'], r['workload'], int(r['passes']), r['tag']): r for r in tot}
LONG = {'static': (6, 2), 'zoom': (3, 1)}
builds = ["m", "gf"]
for w, (lp, sp) in LONG.items():
    print(f'\n## {w} (frames per pass: {"58 files at 1x" if w == "static" else "14 files x 40 zooms"}, 1920x1080, E-cores)')
    per = defaultdict(dict)
    for (b, ww, p, tag), r in runs.items():
        if ww != w:
            continue
        per[(b, tag)][p] = r
    steady = defaultdict(dict)
    for (b, tag), d in per.items():
        if lp in d and sp in d:
            steady[tag][b] = tuple(int(d[lp][k]) - int(d[sp][k]) for k in ('instructions', 'cycles'))
    for b in ("gf",):
        ins = [100 * (v[b][0] / v['m'][0] - 1) for v in steady.values() if b in v and 'm' in v]
        cyc = [100 * (v[b][1] / v['m'][1] - 1) for v in steady.values() if b in v and 'm' in v]
        if ins:
            print(f'{b} vs m, steady passes: instructions {st.median(ins):+.2f} % (pairs {len(ins)}, '
                  f'range {min(ins):+.2f}..{max(ins):+.2f}), cycles {st.median(cyc):+.2f} % '
                  f'(range {min(cyc):+.2f}..{max(cyc):+.2f})')
    for b in builds:
        pk = [int(r['peak_footprint']) for (bb, ww, p, t), r in runs.items() if bb == b and ww == w and p == lp]
        if pk:
            print(f'{b}: peak footprint median {st.median(pk) / 2**20:.1f} MiB (n {len(pk)})')
    for b in builds:
        cpu, gfx = [], []
        for f in glob.glob(f'frames-{b}-{w}-{lp}-*.csv'):
            rows = list(csv.DictReader(open(f)))
            cpu += [float(r['cpu_ms']) for r in rows if int(r['pass']) > 0]
            gfx += [int(r['peak_graphics']) for r in rows]
        if cpu:
            print(f'{b}: frame CPU median {st.median(cpu):.3f} ms, p90 {sorted(cpu)[int(.9 * len(cpu))]:.3f} ms; '
                  f'peak graphics {max(gfx) / 2**20:.1f} MiB')
