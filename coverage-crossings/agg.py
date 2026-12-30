import numpy as np
from PIL import Image
L=lambda p:np.asarray(Image.open(p).convert('RGBA')).astype(int)[...,:3]
G={'clip':[], 'text':[], 'art':[]}
for k in open('harness/moved.txt').read().split():
    g='clip' if 'clippath' in k or '__431__' in k else 'text' if 'text' in k or 'arabic' in k else 'art'; G[g].append(k)
print({g:len(v) for g,v in G.items()})
for name,ks,refs in(('clip',G['clip'],('area','self','chromium')),('text',G['text'],('self','chromium')),('art',G['art'],('self','chromium'))):
    for lo,hi in((1,1),(2,255)):
        for r in refs:
            A=[];B=[]
            for k in ks:
                a,b,c=(L(f'harness/{d}/{k}.png') for d in('frames/s','frames/sb',f'refs/{r}')); d=abs(a-b).max(2); m=(d>=lo)&(d<=hi)
                A+=list(abs(a-c).max(2)[m]);B+=list(abs(b-c).max(2)[m])
            A,B=np.array(A),np.array(B)
            if len(A): print(f'{name} moved {lo}..{hi}: px {len(A)} vs {r}: red {(A>20).sum()} -> {(B>20).sum()}, mean {A.mean():.1f} -> {B.mean():.1f}, worst {A.max()} -> {B.max()}, nearer {(B<A).sum()} farther {(B>A).sum()}')
