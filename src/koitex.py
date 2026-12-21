"""Koi Garden — procedural koi skin. Original code. s = snout..peduncle, v = -1..1 across the back."""
import numpy as np, cv2
TW,TH=1024,512
S,V=np.meshgrid((np.arange(TW)+.5)/TW,((np.arange(TH)+.5)/TH)*2-1)
S=S.astype(np.float32);V=V.astype(np.float32)
def noise(rng,fx,fy,oct=4,warp=0):
    out=np.zeros((TH,TW),np.float32);a=1;t=0
    for o in range(oct):
        nx,ny=max(2,int(fx*2**o)+3),max(2,int(fy*2**o)+3)
        g=rng.random((ny,nx)).astype(np.float32)
        out+=a*cv2.resize(g,(TW,TH),interpolation=cv2.INTER_CUBIC);t+=a;a*=.5
    out/=t; return (out-out.mean())/(out.std()+1e-6)
def ss(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def hexc(h): 
    c=np.array([int(h[i:i+2],16) for i in (1,3,5)],np.float32)/255; return c
def mix(a,b,m): return a*(1-m[...,None])+b*m[...,None]
ASP=2.9 # length of the body against its girth, for round spots
def blobs(rng,pts,rag=.16):
    """union of soft ragged islands -> signed field (>0 inside)"""
    n1=noise(rng,7,4,4)*rag; n2=noise(rng,24,12,3)*rag*.35
    f=np.full((TH,TW),-9.,np.float32)
    for s,v,r,e in pts:
        d=1-np.sqrt(((S-s)*ASP/(r*e))**2+((V-v)*.62/r)**2)
        f=np.maximum(f,d) if True else f
    return f+n1+n2
def edge(f,w=.05): return ss(-w,w,f)
def scales(rng,rows=38,cols=17,big=False):
    """returns per-pixel (radial position in its scale 0 centre..1 rim, scale id random, body mask of scales)"""
    u=S*rows; w=np.arcsin(np.clip(V,-1,1)*.999)/(np.pi/2)*.5+V*.5
    vv=(w*.5+.5)*cols
    best=np.full((TH,TW),9.,np.float32); idr=np.zeros((TH,TW),np.float32); lx=np.zeros_like(best); done=np.zeros((TH,TW),bool)
    tab=rng.random((rows+6,cols+6)).astype(np.float32)
    base=np.floor(u)
    done[:]=False
    for k in (2,1,0):
        i=base-k; off=np.mod(i,2)*.5
        j=np.floor(vv-off); cy=j+.5+off
        dx=(u-i)/2.0; dy=(vv-cy)/.56
        r=np.sqrt(np.clip(dx,0,None)**2*1.0+np.abs(dy)**2.2*.9)
        m=(r<1)&(~done)
        best[m]=r[m]; lx[m]=dx[m]
        idr[m]=tab[(i[m].astype(int)+3)%tab.shape[0],(j[m].astype(int)+3)%tab.shape[1]]
        done|=m
    best[~done]=1
    return best,idr,lx
WHITE='#F2EADC';HI='#C93A17';SUMI='#15161A'
def skin(var,seed,age=1.0):
    """age 0 young .. 1 grown. returns color, height, rough, metal, fin color, fin dark"""
    rng=np.random.default_rng(seed)
    r,idr,lx=scales(rng)
    body=ss(.205,.235,S+.035*V**2)       # scales begin after the gill cover
    lat=np.abs(V)
    low=noise(rng,3,2,3); fine=noise(rng,60,30,3); mid=noise(rng,14,7,4)
    rim=ss(.72,.97,r); cent=1-ss(.0,.75,r)
    W=hexc(WHITE); W=np.broadcast_to(W,(TH,TW,3)).copy()
    W*= (1+.022*low+.012*fine)[...,None]
    metal=0.;rough=.32;glit=np.zeros((TH,TW),np.float32); fin=hexc('#EFE6DA'); find=0.; netk=.10; col=W
    doitsu=False
    def hi_pts(kind):
        j=lambda a:(rng.random()-.5)*a
        if kind=='steps':
            n=rng.choice([2,3,3,4]); xs=np.linspace(.12 if n>2 else .2,.80,n)
            return [(x+j(.05),j(.7),.25+rng.random()*.10,(1.25+rng.random()*.45)*(1 if n<3 else .82 if n==3 else .62)) for x in xs]+[(xs[rng.integers(n)]+j(.1),j(1.3),.16,1.2)]
        if kind=='inazuma':
            return [(.10+.13*i,(.42 if i%2 else -.42)*(1+j(.4)),.27+j(.06),1.25) for i in range(6)]
        if kind=='many':
            return [(.08+.84*rng.random(),j(1.7),.12+rng.random()*.16,1+rng.random()) for _ in range(11)]
    def sumi_pts(n,lo=.2,r0=.06,r1=.13,sp=1.5):
        return [(lo+(.97-lo)*rng.random(),(rng.random()-.5)*sp,r0+rng.random()*(r1-r0),1+rng.random()*1.3) for _ in range(n)]
    hi=np.broadcast_to(hexc(HI),(TH,TW,3))*(1+.05*low+.03*mid)[...,None]
    hi=mix(hi,hexc('#E8682A')*np.ones((TH,TW,3),np.float32),np.clip(.10+.12*low+.25*(1-age),0,.6))
    su=np.broadcast_to(hexc(SUMI),(TH,TW,3)).copy()
    def lay(c,layer,f,w=.045,frag=.10):
        # colour follows the scales at its rim (kiwa / sashi)
        g=f+ (frag*(.5-r))*body
        return mix(c,layer,edge(g,w))
    nose=1-ss(.02,.05,S)
    if var in('kohaku','ginrin','doitsu'):
        f=blobs(rng,hi_pts('inazuma' if var=='ginrin' else rng.choice(['steps','steps','inazuma']))); f=np.minimum(f,(S-.045)*12); f-=ss(.93,1,S)*2
        col=lay(W,hi,f)
        if var=='ginrin': glit=(idr>.30)*np.clip(cent*1.5,0,1)*body*(.6+.7*idr)
        if var=='doitsu': doitsu=True
    elif var=='sanke':
        f=blobs(rng,hi_pts('steps')); f=np.minimum(f,(S-.05)*12); col=lay(W,hi,f)
        g=blobs(rng,sumi_pts(11,.26,.075,.13,1.3),.13); col=lay(col,su,g-.02,.05)
    elif var=='showa':
        f=blobs(rng,hi_pts('steps'),.2); col=lay(W,hi,f)
        a=rng.random()*.5
        pts=[(.03+.12*i+a*.1,(.55 if (i+int(a*4))%2 else -.55)*(1+(rng.random()-.5)*.8),.15+rng.random()*.09,1.4+rng.random()*.6) for i in range(8)]
        g=blobs(rng,pts,.24); col=lay(col,su,g-.02,.05); fin=hexc('#E9E2D8'); find=.75
    elif var=='tancho':
        cx=.115; d=1-np.sqrt(((S-cx)*ASP/.215)**2+(V*.80/.27)**2)+noise(rng,14,8,3)*.035
        col=lay(W,hi,d,.05,0)
    elif var in('shiroutsuri','hiutsuri','kiutsuri'):
        base={'shiroutsuri':W,'hiutsuri':hi,'kiutsuri':np.broadcast_to(hexc('#E3AE33'),(TH,TW,3))*(1+.05*low)[...,None]}[var]
        k=rng.random()*2
        pts=[(.02+.115*i,(.6 if (i+int(k))%2 else -.6)*(1+(rng.random()-.5)*.7),.19+rng.random()*.10,1.25+rng.random()*.7) for i in range(9)]
        g=blobs(rng,pts,.22); col=lay(base,su,g,.05); find=.8; fin={'shiroutsuri':hexc('#ECE5DA'),'hiutsuri':hexc('#D86A3A'),'kiutsuri':hexc('#E2BE62')}[var]
    elif var=='asagi':
        b=mix(np.broadcast_to(hexc('#7F9BB2'),(TH,TW,3)),np.broadcast_to(hexc('#4D6C8A'),(TH,TW,3)),np.clip(.4+.25*low,0,1))
        b=mix(b,np.broadcast_to(hexc('#24394F'),(TH,TW,3)),(1-cent)*.75*(1-rim)*body); b=mix(b,np.broadcast_to(hexc('#D3DEE4'),(TH,TW,3)),rim*.8*body)
        head=np.broadcast_to(hexc('#C9D3D6'),(TH,TW,3))*(1+.03*low)[...,None]; col=mix(head,b,body)
        col=mix(col,hi*1.02,ss(.66,.86,lat+.10*mid)); fin=hexc('#D9764A'); netk=0
    elif var=='shusui':
        doitsu=True; sk=np.broadcast_to(hexc('#A9C3D0'),(TH,TW,3))*(1+.04*low)[...,None]
        col=mix(sk,np.broadcast_to(hexc('#DDE3E1'),(TH,TW,3)),1-body); col=mix(col,hi*1.03,ss(.42,.62,lat+.12*mid)*(1-ss(.94,1.02,lat))*ss(.1,.2,S)); fin=hexc('#D8794E')
    elif var=='goshiki':
        g0=np.broadcast_to(hexc('#A7ABB0'),(TH,TW,3)); col=mix(W*.95,g0,.75*body); col=mix(col,np.broadcast_to(hexc('#23252D'),(TH,TW,3)),(ss(.45,.9,r))*.85*body*np.clip(.85+.2*low,0,1))
        f=blobs(rng,hi_pts('steps')); f=np.minimum(f,(S-.05)*12); h2=mix(hi*.93,su,ss(.6,.95,r)*.42*body); col=lay(col,h2,f); netk=0
    elif var=='yamabuki':
        col=np.broadcast_to(hexc('#DDA42C'),(TH,TW,3))*(1+.05*low)[...,None]; col=mix(col,np.broadcast_to(hexc('#F6D877'),(TH,TW,3)),np.clip(cent*.55*body+.55*(1-body)*(1-lat),0,1)); col=mix(col,np.broadcast_to(hexc('#A46A12'),(TH,TW,3)),rim*.5*body); metal=.45;rough=.27;fin=hexc('#EBC25E');netk=0
    elif var=='platinum':
        col=np.broadcast_to(hexc('#DCDDDA'),(TH,TW,3))*(1+.03*low)[...,None]; col=mix(col,np.broadcast_to(hexc('#FBFBF6'),(TH,TW,3)),cent*.6*body+.4*(1-body)); col=mix(col,np.broadcast_to(hexc('#8E9394'),(TH,TW,3)),rim*.45*body); metal=.45;rough=.25;fin=hexc('#EDEDE8');netk=0
    elif var=='kujaku':
        b=mix(np.broadcast_to(hexc('#E6E4DC'),(TH,TW,3)),np.broadcast_to(hexc('#24262B'),(TH,TW,3)),(1-ss(.12,.62,r))*.8*body)
        f=blobs(rng,hi_pts('steps')+hi_pts('steps')[:2]); f=np.minimum(f,(S-.05)*12)
        o=mix(np.broadcast_to(hexc('#DE7A26'),(TH,TW,3))*(1+.05*low)[...,None],np.broadcast_to(hexc('#5B2612'),(TH,TW,3)),(1-ss(.12,.6,r))*.65*body); col=lay(b,o,f); metal=.4;rough=.27;fin=hexc('#EADFCB');netk=0
    elif var=='chagoi':
        col=np.broadcast_to(hexc('#8C6A3E'),(TH,TW,3))*(1+.05*low)[...,None]; col=mix(col,np.broadcast_to(hexc('#B79058'),(TH,TW,3)),cent*.5*body+.35*(1-body)); col=mix(col,np.broadcast_to(hexc('#4B3519'),(TH,TW,3)),rim*.75*body); fin=hexc('#A6814E');netk=0
    elif var=='ochiba':
        b=np.broadcast_to(hexc('#8E9896'),(TH,TW,3))*(1+.04*low)[...,None]; b=mix(b,np.broadcast_to(hexc('#5C6768'),(TH,TW,3)),rim*.7*body)
        f=blobs(rng,hi_pts('steps')); f=np.minimum(f,(S-.05)*12); o=mix(np.broadcast_to(hexc('#A7672B'),(TH,TW,3))*(1+.06*low)[...,None],np.broadcast_to(hexc('#5F3414'),(TH,TW,3)),rim*.6*body); col=lay(b,o,f); fin=hexc('#B7A88F');netk=0
    elif var=='karashi':
        col=np.broadcast_to(hexc('#CFA64E'),(TH,TW,3))*(1+.04*low)[...,None]; col=mix(col,np.broadcast_to(hexc('#E6C880'),(TH,TW,3)),cent*.45*body+.4*(1-body)); col=mix(col,np.broadcast_to(hexc('#8F6A24'),(TH,TW,3)),rim*.45*body); fin=hexc('#DDBD78');netk=0
    H=np.zeros((TH,TW),np.float32)
    if doitsu:
        # only a zipped double row of large mirror scales on each side of the dorsal line
        rr=np.random.default_rng(seed+5); n=17; q=S*n
        m=np.zeros((TH,TW),np.float32)
        for side in(-1,1):
            i=np.floor(q-(.5 if side>0 else 0)); cx=i+.5+(.5 if side>0 else 0)
            d=np.sqrt(((q-cx)/.62)**2+((V-side*.115)/.115)**2); m=np.maximum(m,(1-ss(.8,1.0,d))*(.45+.55*ss(-.6,.6,(q-cx))))
        m*=ss(.24,.28,S)*(1-ss(.93,.97,S))
        dark=hexc('#1F3550') if var=='shusui' else hexc('#C9BBA8')
        col=mix(col,np.broadcast_to(dark,(TH,TW,3)),m*(.85 if var=='shusui' else .35)); H+=m*.5
    else:
        H+=body*(1-r)*.55*(1-.35*lat)
        if netk: col=col*(1-(netk+.03)*rim*body)[...,None]
        col=col*(1+.05*(idr-.5)*body)[...,None]
    # head: bony plates, nostrils, gill cover
    gill=np.exp(-((S+.035*V**2-.212)/.0065)**2)*ss(.18,.4,lat); H-=gill*.35; col=col*(1-.13*gill)[...,None]
    for sd in(-1,1):
        d=np.exp(-(((S-.043)/.0055)**2+((V-sd*.33)/.045)**2)); col=col*(1-.6*d)[...,None]
        c=np.exp(-((V-sd*(.30+.35*S))/.05)**2)*ss(.05,.1,S)*(1-ss(.17,.2,S)); H-=c*.10
    H+=.02*fine*(1-body)*0
    pink=np.exp(-((S-.02)/.02)**2)*.25; col=mix(col,np.broadcast_to(hexc('#D9A08C'),(TH,TW,3)),pink*(col.mean(2)>.6))
    if glit.any(): col=mix(col,np.ones((TH,TW,3),np.float32),np.clip(glit*.75,0,1))
    col=np.clip(col*(1-.10*ss(.75,1,lat))[...,None],0,1)
    R=np.clip(rough+.06*fine-.14*glit,.08,1); 
    return col.astype(np.float32),H,R.astype(np.float32),np.clip(metal+glit*.5,0,1),fin,find
def fin_tex(seed,fin,dark,var):
    """u = root..tip, v = across. RGBA"""
    rng=np.random.default_rng(seed+77);h,w=256,256
    u,v=np.meshgrid(np.linspace(0,1,w,dtype=np.float32),np.linspace(0,1,h,dtype=np.float32))
    k=13; ray=np.abs(np.mod(v*k+.15*np.sin(u*5),1)-.5)*2; rays=ss(.62,.95,ray); fork=ss(.7,.95,np.abs(np.mod(v*k*2+.15*np.sin(u*5),1)-.5)*2)*ss(.4,.6,u)
    a=np.clip(.86-.52*u+.30*np.maximum(rays,fork),0,1)*(1-ss(.93,1.0,u+.008*np.sin(v*41)))*ss(0,.03,v)*(1-ss(.97,1,v))
    c=np.broadcast_to(fin,(h,w,3)).copy()*(1.0-.14*rays)[...,None]
    if dark:
        n=cv2.resize(rng.random((5,5)).astype(np.float32),(w,h),interpolation=cv2.INTER_CUBIC); m=(1-ss(.18,.62,u+.35*(n-.5)))*dark
        c=c*(1-m[...,None])+hexc(SUMI)*m[...,None]; a=np.clip(a+.3*m,0,1)
    return np.dstack([c,a]).astype(np.float32)
if __name__=='__main__':
    V_='kohaku sanke showa tancho shiroutsuri hiutsuri kiutsuri asagi shusui goshiki yamabuki platinum kujaku chagoi ochiba ginrin doitsu karashi'.split()
    im=[]
    for i,v in enumerate(V_): im.append(cv2.resize((skin(v,100+i)[0][...,::-1]*255).astype(np.uint8),(500,200),interpolation=cv2.INTER_AREA))
    cv2.imwrite('tex/all.png',np.vstack([np.hstack(im[i:i+3]) for i in range(0,18,3)]))
