"""Koi Garden — writes the picture library from the light passes."""
import numpy as np,cv2,sys,os,glob,json
import compose as Q,garden as G
from exr import R
from PIL import Image
import imagequant
OUT='/home/claude/build/lib'; WEB='/home/claude/sanctuary/a'
LI=['dawn','day','cloud','dusk','night']; K=['sky','day','dawn','dusk','lamp']
def load(p): return {k:R(f'garden/{p}_{k}.exr') for k in K}
def png(path,rgba,colors=256):
    im=Image.fromarray(rgba,'RGBA'); im=imagequant.quantize_pil_image(im,dithering_level=1.0,max_colors=colors,min_quality=0,max_quality=100); im.save(path)
def straight(p): a=p[...,3:]; c=p[...,:3]/np.maximum(a,1e-4); return np.dstack([Q.u8(c),Q.u8(a)])
def mask(W,seed=9):
    r=np.random.default_rng(seed); h,w=W.h,W.w; g=cv2.resize(r.random((34,34)).astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC); m=Q.ss(.46,.54,g)
    corner=np.maximum(Q.ss(1.35,1.15,np.hypot(W.X-1.8,W.Y-1.75)),Q.ss(1.05,.85,np.hypot(W.X+1.8,W.Y+1.75))); bank=Q.ss(.02,-.04,W.d)
    return (m*np.maximum(corner,bank)).astype(np.float32)[...,None]
def beds():
    W=Q.Water(1008,1022); e={k:np.dstack([np.zeros((1008,1022,3),np.float32),np.zeros((1008,1022,1),np.float32)]) for k in K}
    for p,n in[(f'G{g}',str(g)) for g in range(4)]+[('GS','s')]:
        if not os.path.exists(f'garden/{p}_lamp.exr'): continue
        gp=load(p)
        for l in LI:
            b,_=Q.compose(gp,e,l,W); im=Image.fromarray(Q.u8(b)); im.save(f'{OUT}/beds/{n}-{l}.jpg',quality=88,subsampling=0); im.save(f'{WEB}/{n}-{l}.webp',quality=86,method=5)
def covers(gs=range(4)):
    W=Q.Water(1008,1022); M=mask(W); z={k:np.zeros((1008,1022,4),np.float32) for k in K}
    for g in gs:
        P={s:load(f'O{g}{s}') for s in G.SE if os.path.exists(f'garden/O{g}{s}_lamp.exr')}
        for i,s in enumerate(G.SE):
            n=G.SE[(i+1)%8]
            if s not in P: continue
            todo=[(s,P[s])]
            if n in P: todo.append((s+'-'+n,{k:P[s][k]*(1-M)+P[n][k]*M for k in K}))
            for name,o in todo:
                for l in LI:
                    _,su=Q.compose(z,o,l,W); q=straight(su); png(f'{OUT}/surfaces/{g}-{name}-{l}.png',q); Image.fromarray(q,'RGBA').save(f'{WEB}/{g}-{name}-{l}.webp',quality=80,alpha_quality=88,method=4)
def slope(W,z,amt,cut):
    gx=cv2.Sobel(z,cv2.CV_32F,1,0,ksize=3);gy=cv2.Sobel(z,cv2.CV_32F,0,1,ksize=3); s=-(gx*.6+gy*.8); s=s/np.percentile(np.abs(s[np.abs(s)>1e-4]),97); a=np.clip(np.abs(s)-cut,0,1)*amt; c=np.where(s>0,1.,.0); return c.astype(np.float32),(a*np.where(s>0,1,.75)).astype(np.float32)
def weather():
    W=Q.Water(1008,1022); m=Q.ss(.07,.13,W.d); k=W.k
    for name,n,amt in(('drizzle',34,.42),('rain',85,.44),('storm',135,.46)):
        r=np.random.default_rng(len(name)); z=np.zeros((1008,1022),np.float32); sp=np.zeros((1008,1022),np.float32)
        for i in range(n):
            x,y=r.uniform(-1.75,1.75,2); R0=r.uniform(.03,.20); d=np.hypot(W.X-x,W.Y-y); f=(1-Q.ss(.06,.20,R0)*.6); z+=np.sin((d-R0)/.034*6.283)*np.exp(-((d-R0+.022)/.034)**2)*f*(.20/(.1+R0))
            if R0<.075:
                sp+=np.exp(-(d/.0085)**2)*.95
                for j in range(r.integers(3,6)): a=r.random()*6.28;q=r.uniform(.018,.045); sp+=np.exp(-(((W.X-x-q*np.cos(a))**2+(W.Y-y-q*np.sin(a))**2)/.0038**2))*.7
        c,a=slope(W,z,amt,.10); a*=m; lm=(~(W.d>0)).astype(np.float32); sp=np.clip(sp,0,1)*(m+.35*lm)*.75; A=np.clip(a+sp*(1-a),0,1); C=(c*a+sp*(1-a))/np.maximum(A,1e-4)
        q=np.dstack([Q.u8(C*.93),Q.u8(C*.97),Q.u8(C),Q.u8(A)]); png(f'{OUT}/weather/{name}.png',q); Image.fromarray(q,'RGBA').save(f'{WEB}/w-{name}.webp',quality=82)
    r=np.random.default_rng(4); z=np.zeros((1008,1022),np.float32)
    for i in range(26): f=r.uniform(4.5,11); a=r.normal()*.28+.5; z+=np.sin((W.X*np.cos(a)+W.Y*np.sin(a))*f*6.283+2.2*W.lump+1.5*np.sin(W.Y*3+i)+r.random()*6.28)*f**-.6
    c,a=slope(W,z,.34,.35); a*=m*Q.ss(-.8,1.2,W.lump+.4*np.sin(W.X*3)); q=np.dstack([Q.u8(c*.92),Q.u8(c*.97),Q.u8(c),Q.u8(a)]); png(f'{OUT}/weather/wind.png',q); Image.fromarray(q,'RGBA').save(f'{WEB}/w-wind.webp',quality=82)
    A=np.zeros((1008,1022),np.float32); r=np.random.default_rng(12)
    for i in range(210):
        x,y=r.uniform(0,1022),r.uniform(0,1008); s=r.uniform(1.4,3.2) if i%7 else r.uniform(4,7.5); o=.95 if s<3.3 else .38; t=np.zeros_like(A); x0,y0=int(x),int(y); b=int(s*4)+2; ys,xs=np.mgrid[max(0,y0-b):min(1008,y0+b),max(0,x0-b):min(1022,x0+b)]; A[ys,xs]=np.maximum(A[ys,xs],o*np.exp(-(((xs-x)**2+(ys-y)**2)/s**2)**1.4))
    q=np.dstack([np.full_like(A,248,np.uint8),np.full_like(A,251,np.uint8),np.full_like(A,255,np.uint8),Q.u8(A)]).astype(np.uint8); png(f'{OUT}/weather/snow.png',q,128); Image.fromarray(q,'RGBA').save(f'{WEB}/w-snow.webp',quality=82)
def koi():
    for f in sorted(glob.glob('fish/raw/*.png')):
        n=os.path.basename(f)[:-4]; a=Image.open(f).convert('RGBA'); 
        # clean, soft rim: no light halo
        x=np.asarray(a).astype(np.float32); al=x[...,3:]/255; al=np.where(al<.02,0,al); x=np.dstack([x[...,:3],al[...,0]*255])
        pre=np.dstack([x[...,:3]*al,x[...,3]]); 
        if n[-1]=='0': pre=cv2.resize(pre,None,fx=.70,fy=.70,interpolation=cv2.INTER_AREA)
        aa=pre[...,3:]/255; q=np.dstack([pre[...,:3]/np.maximum(aa,1e-3),pre[...,3]]).clip(0,255).astype(np.uint8)
        if '_s' in n: Image.fromarray(q,'RGBA').save(f'{WEB}/{n[:3]}.webp',quality=90,alpha_quality=95,method=5)
        else: png(f'{OUT}/koi/{n[:3]}-{n[4]}{n[5]}.png',q)
if __name__=='__main__':
    for d in('beds','surfaces','weather','koi'): os.makedirs(f'{OUT}/{d}',exist_ok=True)
    os.makedirs(WEB,exist_ok=True)
    for a in sys.argv[1:]: {'beds':beds,'covers':covers,'weather':weather,'koi':koi}[a]()
