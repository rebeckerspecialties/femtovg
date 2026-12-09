#!/usr/bin/env python3
"""ladder_identity.py A B GROUP... : every file of the groups through the zoom cycle on one canvas at 480p and
1080p with both builds; reports steps whose frames differ (pixel-exact)."""
import os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.expanduser('~/src/femtovg-wt/zc/tools/svg-harness/scripts'))
import numpy as np
from PIL import Image
from common import build_binary
from corpus import files
from zoom import LADDER
a, b, groups = sys.argv[1], sys.argv[2], sys.argv[3:]
FR = {'p480': ['--frame', '854x480', '--box', '480@187,0'], 'hd': ['--frame', '1920x1080', '--box', '1080@420,0']}
tmp = tempfile.mkdtemp(prefix='li-', dir=os.path.expanduser('~/src/femtovg-wt/runs/zc'))
def job(arg):
    f, fr = arg
    outs = {}
    for build in (a, b):
        pre = os.path.join(tmp, f'{build}-{fr}-{f["key"]}')
        r = subprocess.run([build_binary(build), 'ladder', *FR[fr], '--zooms', ','.join(f'{z:g}' for z in LADDER),
                            f['path'], pre], capture_output=True, text=True, timeout=900)
        outs[build] = pre
        if r.returncode:
            return (f['key'], fr, 'failed: ' + r.stderr[-200:])
    diff = []
    for i in range(len(LADDER)):
        pa, pb = f'{outs[a]}.{i:02}.png', f'{outs[b]}.{i:02}.png'
        x, y = np.asarray(Image.open(pa)), np.asarray(Image.open(pb))
        n = int((x != y).any(axis=-1).sum())
        if n:
            diff.append((i, n))
        os.remove(pa); os.remove(pb)
    return (f['key'], fr, diff)
sel = [f for f in files(groups) if not f.get('animated')]
with ThreadPoolExecutor(6) as pool:
    res = list(pool.map(job, [(f, fr) for f in sel for fr in FR]))
bad = [r for r in res if r[2]]
print(f'{len(sel)} files x 2 framings x {len(LADDER)} steps: {len(res) - len(bad)} ladders identical, {len(bad)} differ')
for r in bad:
    print(r)
os.rmdir(tmp)
