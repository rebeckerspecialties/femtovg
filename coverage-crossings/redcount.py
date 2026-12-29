"""redcount.py A B FRAMES: for moved pixels, red (>20/255) before/after per reference, moves >=16/255, and the window (24x14) that clears most red."""
import sys, os, numpy as np
from PIL import Image
A,B,lst=sys.argv[1:]
L=lambda p:np.asarray(Image.open(p).convert('RGBA')).astype(int)[...,:3]
print('| frame | moved | moved >=16 | max | '+' | '.join(f'{r}: red before | red after | cleared | made | best window centre (cleared)' for r in('chromium','area','self'))+' |')
for kf in open(lst).read().split():
    a,b=L(f'frames/{A}/{kf}.png'),L(f'frames/{B}/{kf}.png'); d=np.abs(a-b).max(2); row=[kf[-60:],int((d>0).sum()),int((d>=16).sum()),int(d.max())]
    for ref in('chromium','area','self'):
        r=L(f'refs/{ref}/{kf}.png'); da,db=np.abs(a-r).max(2),np.abs(b-r).max(2); m=d>0
        cl=(da>20)&(db<=20)&m; mk=(da<=20)&(db>20)&m
        ys,xs=np.nonzero(cl); w='-'
        if len(xs):
            n=[int(((abs(xs-x)<=11)&(abs(ys-y)<=6)).sum()) for x,y in zip(xs,ys)]; i=int(np.argmax(n)); w=f'{xs[i]},{ys[i]} ({n[i]})'
        row+=[int((m&(da>20)).sum()),int((m&(db>20)).sum()),int(cl.sum()),int(mk.sum()),w]
    print('| '+' | '.join(map(str,row))+' |')
