#!/usr/bin/env python3
"""resvg#1189 after merging main (filtra): every reference that differs from main, old (main) and new against
Chrome Canary, Firefox and STP at the suite's 300 px (share beyond 20/255, and beyond 8/255). The SVGs are loaded
from the resvg checkout so relative resources resolve."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import t15
from t15 import shoot, load
D = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 't20')
for line in open(f'{D}/list.txt'):
    n, svg = line.split()
    from PIL import Image
    w, h = Image.open(f'{D}/{n}__old.png').size
    for r in ('chrome', 'firefox', 'stp'):
        out = f'{D}/{n}__{r}.png'
        if not os.path.exists(out): shoot(r, svg, out, w, h)
    old, new = load(f'{D}/{n}__old.png'), load(f'{D}/{n}__new.png')
    cells = []
    for r in ('chrome', 'firefox', 'stp'):
        b = load(f'{D}/{n}__{r}.png')
        f = lambda a, t: (abs(a - b).max(2) > t).mean() * 100
        cells.append(f'{r}: {f(old,20):5.2f} -> {f(new,20):5.2f} ({f(old,8):5.2f} -> {f(new,8):5.2f})')
    print(f'{n:52}', ' | '.join(cells), flush=True)
