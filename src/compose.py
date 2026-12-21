"""Koi Garden — water, light and weather. Turns light passes into the 2 layers of the widget:
   bed (opaque: garden + pond floor) and surface (transparent: veil, glints, shadows, plants). Koi swim between them. Original code."""
import numpy as np,cv2,garden as G
from exr import R
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
C=lambda *a: np.float32(a)
def lin(h): return G.srgb(h).astype(np.float32)
def enc(x): x=np.clip(x,0,1); return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def tone(x): x=np.maximum(x,0)*1.12; y=x*(1+x*.18)/(1+x*.62); l=y.mean(-1,keepdims=True); return np.clip(l+(y-l)*1.06,0,1)
class Water:
    def __init__(s,h,w,seed=3):
        s.h,s.w=h,w; k=w/G.VW; s.k=k
        X,Y=np.meshgrid((np.arange(w)+.5)/k-G.VW/2,G.VH/2-(np.arange(h)+.5)/k); s.X,s.Y=X.astype(np.float32),Y.astype(np.float32)
        d=G.shore(s.X,s.Y); s.d=d.astype(np.float32); s.depth=np.clip(-G.height(s.X,s.Y),0,1).astype(np.float32)
        r=np.random.default_rng(seed)
        def waves(n,lo,hi,p):
            z=np.zeros((h,w),np.float32)
            for i in range(n):
                f=lo*(hi/lo)**r.random(); a=r.random()*6.283; z+=np.sin((s.X*np.cos(a)+s.Y*np.sin(a))*f*6.283+r.random()*6.283+.9*np.sin(s.Y*1.7*np.cos(a)+s.X*2.1+i))*f**-p
            return z/np.std(z)
        s.wave=waves(34,.6,4.2,1.1); s.gx=cv2.Sobel(s.wave,cv2.CV_32F,1,0,ksize=5)/48*k/100; s.gy=cv2.Sobel(s.wave,cv2.CV_32F,0,1,ksize=5)/48*k/100
        # caustics: rays through the wavy surface, gathered on the bed
        S=2; hh,ww=h*S,w*S; big=waves(40,1.5,5.2,1.0); big=cv2.resize(big,(ww,hh),interpolation=cv2.INTER_CUBIC); gx=cv2.Sobel(big,cv2.CV_32F,1,0,ksize=5)/48; gy=cv2.Sobel(big,cv2.CV_32F,0,1,ksize=5)/48
        xx,yy=np.meshgrid(np.arange(ww,dtype=np.float32),np.arange(hh,dtype=np.float32)); lp=cv2.Laplacian(cv2.GaussianBlur(big,(0,0),3),cv2.CV_32F,ksize=5); q=1.15/np.std(cv2.Sobel(gx,cv2.CV_32F,1,0,ksize=5)/48+cv2.Sobel(gy,cv2.CV_32F,0,1,ksize=5)/48); px=xx+gx*q; py=yy+gy*q
        ac=np.zeros((hh+2,ww+2),np.float32); ix=np.clip(px,0,ww-1);iy=np.clip(py,0,hh-1);x0=ix.astype(int);y0=iy.astype(int);fx=ix-x0;fy=iy-y0
        for dx in(0,1):
            for dy in(0,1): ac+=np.bincount(((y0+dy)*(ww+2)+x0+dx).ravel(),((fx if dx else 1-fx)*(fy if dy else 1-fy)).ravel(),(hh+2)*(ww+2)).reshape(hh+2,ww+2).astype(np.float32)
        ac=cv2.GaussianBlur(ac[:hh,:ww],(0,0),1.5*S*k/200); s.ca=np.clip(cv2.resize(ac,(w,h),interpolation=cv2.INTER_AREA),0,4)
        s.lump=waves(16,.25,1.1,.6); s.fine=waves(46,2.2,8.5,.75); s.fx=cv2.Sobel(s.fine,cv2.CV_32F,1,0,ksize=5); s.fy=cv2.Sobel(s.fine,cv2.CV_32F,0,1,ksize=5)
    def refract(s,img,amt=.012):
        m=ss(.0,.10,s.d); a=amt*s.k*m; return cv2.remap(img,(np.arange(s.w,dtype=np.float32)[None]+s.gx*a*9),(np.arange(s.h,dtype=np.float32)[:,None]+s.gy*a*9),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
# light: weights of the passes, veil colour + strength, caustics, glint colour + strength
L={
 'day':  dict(sky=C(.42,.46,.50),day=C(1.0,.94,.82),veil=('#1C5A4B',.12),ca=1.0,gl=('#EAF6F2',.30),exp=1.32),
 'cloud':dict(sky=C(.74,.80,.84),day=C(.05,.05,.05),veil=('#34544F',.20),ca=.0,gl=('#CFDDDD',.26),exp=1.05),
 'dawn': dict(sky=C(.44,.42,.46),dawn=C(1.05,.66,.38),veil=('#4C5A4C',.17),ca=.25,gl=("#FFDDAA",.32),exp=1.22),
 'dusk': dict(sky=C(.40,.35,.40),dusk=C(1.15,.56,.25),veil=('#4A3F33',.20),ca=.22,gl=("#FFB873",.34),exp=1.36),
 'night':dict(sky=C(.066,.098,.150),day=C(.090,.140,.215),lamp=C(4.2,2.05,.72),veil=('#05151A',.50),ca=.0,gl=('#C6DAEE',.20),exp=1.0)}
def lit(p,l):
    out=0
    for k in('sky','day','dawn','dusk','lamp'):
        if k in l: out=out+p[k][...,:3]*l[k]
    return out*l['exp']
def compose(gp,op,light,W):
    l=L[light]; g=lit(gp,l); m=ss(-.005,.035,W.d)[...,None]
    sun=m*ss(.04,.25,W.d)[...,None]
    g=W.refract(g); ca=(W.ca-1)[...,None]
    key=C(1.,.95,.82) if light=='day' else C(1,.75,.5)
    g=g*(1+sun*l['ca']*np.clip(ca,-.5,2.4)*.80)+sun*l['ca']*np.clip(ca,0,2.5)*.030*key
    lampf=np.exp(-((W.X-G.LAN[0])**2+(W.Y-G.LAN[1])**2)/(2*.62**2))[...,None]
    if light=='night': g=g*(1+0*m)
    # surface layer, premultiplied, in display space so that iOS blends it as we do
    vc,va=l['veil']; va=va*m*(.80+.20*ss(.05,.5,W.d)[...,None]); vcol=enc(tone(lin(vc)*np.ones_like(g)))
    if light=='night':
        va=va*(1-.55*lampf); vcol=vcol*(1-lampf)+enc(tone(lin('#5A3A16')*np.ones_like(g)*.5))*lampf
    A=va*1.; P=vcol*A
    def over(c,a):
        nonlocal A,P; P=c*a+P*(1-a); A=a+A*(1-a)
    # soft sheen of the sky and fine glints on the slopes that face the light
    dx,dy={'dawn':(-.9,.4),'dusk':(.9,-.35),'night':(.3,-.8)}.get(light,(-.6,-.7)); sl=(W.gx*dx+W.gy*dy); sl=sl/sl.std(); fs=W.fx*dx+W.fy*dy; fs=fs/fs.std(); gc=enc(tone(lin(l['gl'][0])*np.ones_like(g)))
    sh=(ss(-.2,2.6,sl*.6+W.lump*.9)*(.55+.45*ss(-1,1.6,fs)))[...,None]; gl=(ss(1.45,2.3,fs*.92+W.lump*.5)*ss(-.6,1.4,sl))[...,None]
    region=1.
    if light=='night': # the moon's path, far from the lantern
        region=np.exp(-(((W.X-.55)/.55)**2+((W.Y+.35)/.95)**2))[...,None]; 
        wl=np.exp(-(((W.X+.70)/.55)**2+((W.Y-.72)/.5)**2))[...,None]; over(enc(tone(lin('#FFB45C')*np.ones_like(g))),m*wl*(sh*.22+gl*.40))
        over(gc,m*region*(sh*.20+gl*.55))
    else: over(gc,m*(sh*l['gl'][1]*.42+gl*l['gl'][1]*.95))
    if l['ca']: over(np.ones_like(g)*key,sun*l['ca']*np.clip(ca-.35,0,1.8)*.13)
    # plants: shadow on the water, then the plants
    oa=np.clip(op['sky'][...,3:],0,1); hi=np.clip(oa,0,1)[...,0]
    off={'day':(.055,.065),'dawn':(.12,-.05),'dusk':(-.12,.04),'cloud':(0,.02),'night':(.03,.035)}[light]; st={'day':.50,'dawn':.36,'dusk':.40,'cloud':.24,'night':.30}[light]
    T=np.float32([[1,0,off[0]*W.k],[0,1,off[1]*W.k]]); sd=cv2.GaussianBlur(cv2.warpAffine(hi,T,(W.w,W.h),borderMode=cv2.BORDER_REPLICATE),(0,0),.030*W.k)[...,None]; over(np.zeros_like(g)+enc(lin('#04100D')),sd*st)
    pl=lit(op,l); col=enc(tone(pl/np.maximum(oa,.02))); over(col,oa)
    if light=='night': # warm light that spills from under the lantern's roof, over everything near it
        rr=np.hypot(W.X-G.LAN[0],W.Y-G.LAN[1]); halo=(ss(.27,.33,rr)*np.exp(-np.maximum(rr-.30,0)/.30))[...,None]; over(np.zeros_like(g)+enc(lin('#FFB256')),halo*.34)
    bed=enc(tone(g))
    if light=='night': bed=np.clip(bed*(1+.95*m*(1-.6*lampf)),0,1)  # the veil takes this light away again, from the koi too
    return bed,np.dstack([P,A[...,0]])
def u8(x): return (np.clip(x,0,1)*255+.5).astype(np.uint8)
