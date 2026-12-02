"""Render the PR zoom matrix with fixed device-space pivots and browser references."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import csv
import sys

import numpy as np
from PIL import Image, ImageDraw
from common import DIFF_LEVEL, FRAMINGS, Framing, load, ref_png, ref_label
from corpus import resolve
from refs import reference
from sheet import font, heat, picture
from zoom import ladder

destination = Path(sys.argv[1])
scratch = Path(sys.argv[2])
zoom_in = [0.25,0.33,0.5,0.65,0.75,0.9,1,1.25,1.5,1.75,2,2.5,3,3.5,4]
zooms = zoom_in + zoom_in[-2:0:-1]
case_data = [
    ('422 cusp', 'issues__422__cusp', (230,111.05), (175,99,110,25)),
    ('423 bars and ring', 'issues__423__repro', (230,90), (175,55,110,67)),
    ('433 short sliver', 'issues__433__s_flat_dy0.25', (230,130), (175,123,110,23)),
]
layouts = []
for index,(name,key,pivot,box) in enumerate(case_data):
    source = resolve(key)
    base = Framing(f'matrix{index}', pivot=pivot)
    for zoom in zoom_in:
        frame = base.with_zoom(zoom)
        FRAMINGS[frame.name] = frame
    layouts.append((name,source,base,box))

def capture(item):
    f,fr = item
    status = reference('chromium',f,fr)
    if status not in ('made','kept'):
        raise RuntimeError(f'{f["key"]} {fr}: {status}')

with ThreadPoolExecutor(5) as pool:
    list(pool.map(capture,[(f,base.with_zoom(z).name) for _,f,base,_ in layouts for z in zoom_in]))

panels = []
for name,f,base,box in layouts:
    rows=[]
    for build in ('before','after'):
        prefix = scratch / f'{base.name}-{build}'
        rows.append(ladder(build,f,base,zooms,str(prefix)))
    refs={z:ref_png('chromium',f['key'],base.with_zoom(z).name) for z in zoom_in}
    panels.append((name, box, rows, refs))

frames=[]
stats=[]
pad=10
col=220
gap=10
row_sizes=[box[3]*2+25 for _,box,_,_ in panels]
for i,z in enumerate(zooms):
    canvas=Image.new('RGB',(5*(col+gap)+2*pad,sum(row_sizes)+70),'#f7f7f7')
    text=ImageDraw.Draw(canvas)
    text.text((pad,7),f'{z:g}× SVG zoom · 460 × 260 render · 2× pixel crops',font=font(16),fill='#222222')
    for j,label in enumerate(('Before','After','Chromium','Before vs Chromium','After vs Chromium')):
        text.text((pad+j*(col+gap),36),label,font=font(14),fill='#333333')
    y=57
    for name,box,rows,refs in panels:
        a,b,r=[load(p) for p in (rows[0][i],rows[1][i],refs[z])]
        da,db=np.abs(a-r).max(2),np.abs(b-r).max(2)
        x0,y0,w,h=box
        before,after=[int(np.count_nonzero(d[y0:y0+h,x0:x0+w]>DIFF_LEVEL)) for d in (da,db)]
        stats.append((i,z,name,before,after))
        text.text((pad,y),f'{name} · {before} to {after} crop pixels >20/255',font=font(13),fill='#222222')
        ims=[picture(im,box,2,1) for im in (a,b,r)]+[heat(d,box,2,1,False) for d in (da,db)]
        for j,img in enumerate(ims):
            canvas.paste(img,(pad+j*(col+gap),y+20))
        y+=2*h+25
    frames.append(canvas)
destination.mkdir(parents=True,exist_ok=True)
with (destination/'zoom-matrix.csv').open('w') as out:
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow(('frame','zoom','case','before_outliers','after_outliers'));writer.writerows(stats)
durations=[620 if zooms[i] in (0.25,1,4) else 360 for i in range(len(zooms))]
frames[0].save(destination/'zoom-matrix.gif',save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=True)
frames[0].save(destination/'zoom-matrix.webp',save_all=True,append_images=frames[1:],duration=durations,loop=0,lossless=True,method=4)
frames[zooms.index(1)].save(destination/'zoom-matrix-still.png')
