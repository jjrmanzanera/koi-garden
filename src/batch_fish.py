import sys,os,fishscene as F; from collection import *
os.makedirs('fish/raw',exist_ok=True)
jobs=[(c,'s',0.,0.,0.,1) for c in C]
for age in (0,1):
    for c in C: jobs+=[(c,n,b,p,.42,age) for n,b,p in POSES]
for c,n,b,p,amp,age in jobs:
    f=f'/home/claude/build/fish/raw/{c[0]}_{n}{age}.png'
    if not os.path.exists(f): F.shoot(f,c[1],c[2],age,b,p,amp,spp=32)
