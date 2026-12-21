"""Koi Garden — Kyoto-style garden pond seen from straight above, modelled procedurally and path traced (Cycles). Original code.
1 unit = 100 pt of the widget. View 3.65 x 3.60."""
import bpy,numpy as np,math,sys,os,time,cv2
VW,VH=3.65,3.60; PX=300
rng=np.random.default_rng(1921)
SUNS={'day':((-.55,.62,1.25),4.2,2.5),'dawn':((-1.0,-.42,.50),4.2,3.0),'dusk':((1.0,.30,.42),4.4,3.0)}
LAN=(-1.27,1.23)
def srgb(h):
    c=np.array([int(h[i:i+2],16) for i in(1,3,5)])/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def vnoise(p,seed,f,octv=3):
    from scipy.ndimage import map_coordinates
    r=np.random.default_rng(seed);o=0;a=1
    for k in range(octv):
        g=r.random((24,24,24)).astype(np.float32)*2-1; q=(p*f*2**k+r.random(3)*24); o=o+a*map_coordinates(g,q.T%23.999,order=1,mode='grid-wrap');a*=.5
    return o
def shore(x,y):
    """>0 in the water: distance-like"""
    a=np.arctan2(y,x); w=1+.030*np.sin(3*a+1.1)+.022*np.sin(5*a+.4)+.014*np.sin(9*a+2.)
    f=1-(np.abs(x/(1.66*w))**3.3+np.abs(y/(1.66*w))**3.3)**(1/3.3)
    for cx,cy,r in((-1.62,1.62,.93),(1.75,-1.72,.76),(1.85,1.7,.62),(-1.8,-1.75,.66)): f=np.minimum(f,(np.hypot(x-cx,y-cy)-r)/1.5)
    return f*1.5
def height(x,y):
    d=shore(x,y); z=np.where(d>0,-.62*(1-np.exp(-d*3.4))-.02,np.minimum(.02+(-d)*.45,.16)); return z
# ---------- mesh helpers
def obj(name,co,faces,mat,col=None,smooth=True,uv=None):
    me=bpy.data.meshes.new(name); co=np.asarray(co,np.float32); faces=np.asarray(faces,np.int32); k=faces.shape[1]
    me.vertices.add(len(co)); me.vertices.foreach_set('co',co.ravel()); me.loops.add(faces.size); me.loops.foreach_set('vertex_index',faces.ravel()); me.polygons.add(len(faces)); me.polygons.foreach_set('loop_start',np.arange(0,faces.size,k,dtype=np.int32))
    if col is not None: 
        at=me.attributes.new('Col','FLOAT_COLOR','POINT'); at.data.foreach_set('color',np.concatenate([col,np.ones((len(col),1))],1).astype(np.float32).ravel())
    me.update(calc_edges=True); me.polygons.foreach_set('use_smooth',np.full(len(faces),smooth)); me.materials.append(mat)
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); return o
class Bag:
    def __init__(s): s.c=[];s.f=[];s.k=[];s.n=0
    def add(s,co,f,col):
        s.c.append(co);s.f.append(np.asarray(f)+s.n);s.k.append(np.broadcast_to(col,(len(co),3)) if np.ndim(col)==1 else col);s.n+=len(co)
    def done(s,name,mat,smooth=True): return obj(name,np.concatenate(s.c),np.concatenate(s.f),mat,np.concatenate(s.k),smooth) if s.c else None
def rot(yaw,pitch=0,roll=0):
    cy,sy,cp,sp,cr,sr=math.cos(yaw),math.sin(yaw),math.cos(pitch),math.sin(pitch),math.cos(roll),math.sin(roll)
    return np.array([[cy,-sy,0],[sy,cy,0],[0,0,1]])@np.array([[cp,0,sp],[0,1,0],[-sp,0,cp]])@np.array([[1,0,0],[0,cr,-sr],[0,sr,cr]])
def grid(nu,nv,off=0): 
    i,j=np.meshgrid(np.arange(nu-1),np.arange(nv-1),indexing='ij'); a=(i*nv+j).ravel(); return np.stack([a,a+1,a+nv+1,a+nv],1)+off
# ---------- materials
class M:
    def __init__(s,name):
        s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=s.t.nodes['Principled BSDF']; s.out=s.t.nodes['Material Output']
    def n(s,k,**p):
        x=s.t.nodes.new(k)
        for a,v in p.items(): setattr(x,a,v)
        return x
    def l(s,a,b): s.t.links.new(a,b)
    def noise(s,scale,detail=6,rough=.6,vec=None):
        x=s.n('ShaderNodeTexNoise'); x.inputs['Scale'].default_value=scale;x.inputs['Detail'].default_value=detail;x.inputs['Roughness'].default_value=rough
        if vec: s.l(vec,x.inputs['Vector'])
        return x.outputs[0]
    def ramp(s,fac,stops):
        r=s.n('ShaderNodeValToRGB'); e=r.color_ramp.elements
        while len(e)<len(stops): e.new(.5)
        for q,(p,c) in zip(e,stops): q.position=p;q.color=(*(srgb(c) if isinstance(c,str) else (c,c,c)),1)
        s.l(fac,r.inputs[0]); return r.outputs[0]
    def mix(s,a,b,f,mode='MIX'):
        x=s.n('ShaderNodeMix',data_type='RGBA',blend_type=mode); 
        for v,i in((f,0),(a,6),(b,7)):
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            elif isinstance(v,str): x.inputs[i].default_value=(*srgb(v),1)
            else: s.l(v,x.inputs[i])
        return x.outputs[2]
    def math(s,op,a,b=0,c=0,clamp=False):
        x=s.n('ShaderNodeMath',operation=op,use_clamp=clamp)
        for v,i in((a,0),(b,1),(c,2)):
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: s.l(v,x.inputs[i])
        return x.outputs[0]
    def geo(s):
        g=s.n('ShaderNodeNewGeometry'); x=s.n('ShaderNodeSeparateXYZ'); s.l(g.outputs['Position'],x.inputs[0]); n=s.n('ShaderNodeSeparateXYZ'); s.l(g.outputs['Normal'],n.inputs[0]); return g.outputs['Position'],x.outputs[2],n.outputs[2]
    def bump(s,h,st,dist):
        b=s.n('ShaderNodeBump'); b.inputs['Strength'].default_value=st;b.inputs['Distance'].default_value=dist;s.l(h,b.inputs['Height']);s.l(b.outputs[0],s.b.inputs['Normal'])
    def water(s,col,z):
        """light lost with depth: everything under z=0 fades to deep jade; wet band at the waterline"""
        d=s.math('MAXIMUM',s.math('MULTIPLY',z,-1),0); f=s.math('SUBTRACT',1,s.math('EXPONENT',s.math('MULTIPLY',d,-3.9)))
        f=s.math('MULTIPLY',f,1.0,clamp=True); wet=s.ramp(z,[(0,.42),(.035,.5),(.075,1.)]) 
        c=s.mix(col,wet,1.0,'MULTIPLY'); return s.mix(c,'#173F36',f)
SNOW=0
def rockmat(name,moss,tone=0):
    m=M(name); p,z,nz=m.geo(); oi=m.n('ShaderNodeObjectInfo').outputs['Random']
    a=m.noise(3.2,8,.62,p); b=m.noise(38,6,.7,p); base=m.ramp(a,[(.28,'#4A4F50'),(.45,'#6E716C'),(.58,'#8A877D'),(.75,'#A19B8D')]); base=m.mix(base,m.ramp(b,[(.35,'#3A3E40'),(.5,'#808080'),(.7,'#C9C4B6')]),.35,'OVERLAY')
    base=m.mix(base,m.ramp(oi,[(0,'#6C7678'),(.5,'#8B867A'),(1,'#7B7268')]),.45,'MULTIPLY'); base=m.mix(base,base,.35,'ADD')
    li=m.ramp(m.noise(9,4,.6,p),[(.60,0.),(.66,1.)]); base=m.mix(base,'#A9AD98',m.math('MULTIPLY',li,.35))
    g=m.math('ADD',m.math('MULTIPLY',m.noise(4.2,7,.62,p),1.0),m.math('MULTIPLY',nz,.22)); lo=.86-.36*moss
    mk=m.ramp(m.math('ADD',g,m.math('MULTIPLY',m.math('SUBTRACT',oi,.5),.16)),[(lo,0.),(min(.99,lo+.06),1.)]); mk=m.math('MULTIPLY',mk,m.ramp(z,[(.03,0.),(.07,1.)]))
    mo=m.ramp(m.noise(58,6,.8,p),[(.3,'#16240B'),(.5,'#30471A'),(.72,'#5F762F')]); c=m.mix(base,mo,mk)
    if SNOW: sn=m.ramp(m.math('ADD',nz,m.math('MULTIPLY',m.noise(5,5,.6,p),.5)),[(.98,0.),(1.0,1.)]); sn=m.math('MULTIPLY',sn,m.ramp(z,[(.05,0.),(.09,1.)])); c=m.mix(c,'#EEF3F6',sn)
    m.l(m.water(c,z),m.b.inputs['Base Color']); m.b.inputs['Roughness'].default_value=.62
    h=m.math('ADD',m.math('MULTIPLY',b,.5),m.math('MULTIPLY',m.math('MULTIPLY',m.noise(75,3,.7,p),mk),1.3)); m.bump(h,.7,.03); return m.m
def groundmat(moss):
    m=M('ground'); p,z,nz=m.geo(); a=m.noise(2.2,7,.6,p); f=m.noise(64,7,.8,p); f2=m.noise(150,3,.75,p)
    grn=m.ramp(m.math('ADD',m.math('MULTIPLY',a,.6),m.math('MULTIPLY',f,.4)),[(.30,'#131F0A'),(.44,'#263C14'),(.55,'#3F5A20'),(.70,'#6B7D34')])
    soil=m.ramp(f,[(.3,'#2A221A'),(.5,'#4B3F30'),(.7,'#6E604A')]); lo=.72-.42*moss
    k=m.ramp(m.math('ADD',m.math('MULTIPLY',m.noise(5,7,.65,p),.8),m.math('MULTIPLY',f,.2)),[(lo-.05,0.),(lo+.05,1.)]); land=m.mix(soil,grn,k)
    if SNOW: land=m.mix(land,'#EDF2F5',m.ramp(m.math('ADD',a,m.math('MULTIPLY',f,.25)),[(.44,0.),(.56,.96)]))
    silt=m.ramp(m.math('ADD',m.math('MULTIPLY',a,.5),m.math('MULTIPLY',f,.5)),[(.3,'#3C4236'),(.5,'#5E6350'),(.7,'#858468')])
    c=m.mix(silt,land,m.ramp(z,[(.0,0.),(.03,1.)])); m.l(m.water(c,z),m.b.inputs['Base Color']); m.b.inputs['Roughness'].default_value=.9
    m.bump(m.math('ADD',f,m.math('MULTIPLY',f2,.7)),1.,.05); return m.m
def leafmat(name,rough=.42,trans=.35,spec=.5):
    m=M(name); at=m.n('ShaderNodeAttribute',attribute_name='Col'); p,_,_=m.geo(); v=m.ramp(m.noise(30,3,.6,p),[(.3,.78),(.7,1.12)]); c=m.mix(at.outputs[0],v,1.,'MULTIPLY')
    m.l(c,m.b.inputs['Base Color']); m.b.inputs['Roughness'].default_value=rough; m.b.inputs['Specular IOR Level'].default_value=spec
    t=m.n('ShaderNodeBsdfTranslucent'); m.l(c,t.inputs[0]); x=m.n('ShaderNodeMixShader'); x.inputs[0].default_value=trans; m.l(m.b.outputs[0],x.inputs[1]); m.l(t.outputs[0],x.inputs[2]); m.l(x.outputs[0],m.out.inputs[0]); return m.m
# ---------- things
_ico={}
def ico(n):
    if n not in _ico:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=n,radius=1); o=bpy.context.object; me=o.data; v=np.array([x.co[:] for x in me.vertices]); f=np.array([p.vertices[:] for p in me.polygons]); bpy.data.objects.remove(o); _ico[n]=(v,f)
    return _ico[n]
def boulder(seed,n=5,planes=15,round_=16):
    r=np.random.default_rng(seed); v,f=ico(n); nrm=r.normal(size=(planes,3)); nrm/=np.linalg.norm(nrm,axis=1)[:,None]; nrm[0]=(.08*r.normal(),.08*r.normal(),1); d=r.uniform(.62,1.,planes); d[0]=.62
    t=(v@nrm.T)/d; rad=1/(np.sum(np.clip(t,1e-4,None)**round_,1)**(1/round_)); p=v*np.clip(rad,.3,1.35)[:,None]; p*=(1+.055*vnoise(p,seed,2.2,4)+.02*vnoise(p,seed+1,9,2))[:,None]; return p,f
def rock(x,y,s,seed,mat,z=None,flat=.62,n=5):
    r=np.random.default_rng(seed+9); p,f=boulder(seed,n); p=p*np.array([s*r.uniform(.85,1.25),s*r.uniform(.72,1.),s*flat]); p=p@rot(r.uniform(0,6.28)).T
    o=obj('rock',p,f,mat); o.location=(x,y,(z if z is not None else 0)); return o
def maple(bag,x,y,z,s,yaw,col,r,tilt=.35):
    A=np.radians([-128,-84,-42,0,42,84,128]); Ln=np.array([.42,.70,.93,1.06,.93,.70,.42])*r.uniform(.92,1.08,7); pts=[(0,0,0)]; 
    for i in range(7):
        a,l=A[i],Ln[i]; w=.125
        if i==0: pts.append((.10*math.cos(a-.5),.10*math.sin(a-.5),0))
        for rr,da in((.42,-w*1.05),(.60,-w*1.0),(.80,-w*.42),(1.0,0),(.80,w*.42),(.60,w*1.0),(.42,w*1.05)): pts.append((l*rr*math.cos(a+da),l*rr*math.sin(a+da),-.22*(l*rr)**2+(.05 if da==0 else 0)))
        if i<6: b=(A[i]+A[i+1])/2; pts.append((.30*math.cos(b),.30*math.sin(b),.05))
        else: pts.append((.10*math.cos(a+.5),.10*math.sin(a+.5),0))
    p=np.array(pts); n=len(p); f=[(0,i,i+1) for i in range(1,n-1)]
    c=np.repeat(np.asarray(col)[None],n,0); c[0]*=.72; R=rot(yaw,r.normal()*tilt,r.normal()*tilt); bag.add(p@R.T*s+(x,y,z),f,c)
def tube(bag,pts,r0,r1,col,k=8):
    pts=np.array(pts,float); n=len(pts); T=np.gradient(pts,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]; U=np.cross(T,[0,0,1.]); U/=np.linalg.norm(U,axis=1)[:,None]+1e-9; W=np.cross(T,U); a=np.linspace(0,2*math.pi,k); rr=np.linspace(r0,r1,n)
    co=(pts[:,None]+rr[:,None,None]*(np.cos(a)[None,:,None]*U[:,None]+np.sin(a)[None,:,None]*W[:,None])).reshape(-1,3); q=grid(n,k); bag.add(co,np.concatenate([q[:,:3],q[:,[0,2,3]]]),col)
def branch(r,p0,ang,ln,n=14,wob=.10,z1=0):
    p=[np.array(p0,float)]; a=ang
    for i in range(n): a+=r.normal()*wob; p.append(p[-1]+np.array([math.cos(a),math.sin(a),z1+r.normal()*.05])*ln/n)
    return p
def pad(bag,x,y,R,yaw,r,age,z=.012):
    na,nr=140,14; g=.16; a=np.linspace(g,2*math.pi-g,na); q=np.linspace(0,1,nr); AA,Q=np.meshgrid(a,q,indexing='ij'); rim=1+.018*np.sin(AA*7+r.random()*6)+.012*np.sin(AA*13+r.random()*6); rr=Q*rim*R
    zz=z+.010*Q**6*(1+.6*np.sin(AA*3+r.random()*6))+.004*np.sin(AA*5+r.random()*6)*Q; co=np.stack([x+rr*np.cos(AA+yaw),y+rr*np.sin(AA+yaw),zz],-1).reshape(-1,3)
    vein=np.clip(1-np.abs(np.mod(AA*22/(2*math.pi),1)-.5)*7,0,1)*(1-Q*.55)*(Q>.05); 
    base=srgb(['#4E7A2E','#5C8A38','#3F6B2C','#6F9440'][r.integers(4)])*(.85+.3*r.random()); warm=srgb('#8A5A2A'); t=np.clip((Q-.86)/.14,0,1)**2*(.25+.5*r.random())+age*np.clip(vnoise(co,int(r.integers(999)),6,3).reshape(Q.shape)*1.6-.1,0,1)*.7
    c=base*(1-.10*Q[...,None])*(1+.55*vein[...,None]); c=c*(1-t[...,None])+warm*t[...,None]; bag.add(co,np.concatenate([(h:=grid(na,nr))[:,:3],h[:,[0,2,3]]]),c.reshape(-1,3))
def petals(bag,x,y,z,R,r,col,tip,rings=((10,1.,.25),(9,.78,.62),(7,.52,1.0)),wid=.30,center='#E8B93A',notch=0,rs=None):
    for k,(n,l,up) in enumerate(rings):
        o=r.random()*6
        for i in range(n):
            u,v=np.meshgrid(np.linspace(0,1,8),np.linspace(-1,1,7),indexing='ij'); w=wid*np.sin(np.clip(u,.0,1)**.8*math.pi*.97)**.75*l+.01; X=l*u*(1-notch*(1-np.abs(v))*u**6); Y=v*w; Z=up*(X**1.3)*.55+.22*v**2*w
            p=np.stack([X*math.cos(up*.75),Y,Z],-1).reshape(-1,3)*R; q=grid(8,7); c=(np.asarray(col)[None]*(1-u.ravel()[:,None]**1.6)+np.asarray(tip)[None]*u.ravel()[:,None]**1.6)
            bag.add(p@rot(o+i*2*math.pi/n+r.normal()*.05).T+(x,y,z+.004*k),np.concatenate([q[:,:3],q[:,[0,2,3]]]),c)
    v,f=ico(2); bag.add(v*np.array([1,1,.6])*R*.17+(x,y,z+R*.16),f,srgb(center))
def fern(bag,x,y,z,s,r,col,n=11):
    o=r.random()*6
    for i in range(n):
        a=o+i*2*math.pi/n+r.normal()*.14; L=s*r.uniform(.72,1.1); m=22; t=np.linspace(0,1,m); cv=r.normal()*.35
        ax=np.stack([L*t*np.cos(a+cv*t),L*t*np.sin(a+cv*t),L*(.55*t-.75*t**2)],-1)+(x,y,z); tube(bag,ax,.004*s/.3,.001,col*.7,5)
        for j in range(2,m):
            w=L*.24*math.sin(min(1,(t[j]*1.02))**.75*math.pi)**.8+.004; aa=a+cv*t[j]*1.6
            for sd in(-1,1):
                b=aa+sd*1.18; d=np.array([math.cos(b),math.sin(b),-.10]); e=np.array([math.cos(aa),math.sin(aa),0]); h=L/m*.62; p=ax[j]
                bag.add(np.array([p-e*h*.5,p+d*w*.5-e*h*.62,p+d*w+e*h*.4,p+d*w*.5+e*h*.55,p+e*h*.5]),[(0,1,2),(0,2,3),(0,3,4)],col*r.uniform(.8,1.15)*(.9+.25*t[j]))
def tuft(bag,x,y,z,s,r,cols,n=60,arc=1.,face=None):
    for i in range(n):
        a=(r.random()*2*math.pi if face is None else face+r.normal()*.75); L=s*r.uniform(.55,1.15); k=8; t=np.linspace(0,1,k); cv=r.normal()*.5
        ax=np.stack([L*t*np.cos(a+cv*t),L*t*np.sin(a+cv*t),L*(1.05*t-1.15*arc*t**2)],-1)+(x+r.normal()*s*.09,y+r.normal()*s*.09,z); w=.0062*(s/.3)**.5*(1-t**2.2)+.0004; nn=np.stack([-np.sin(a+cv*t),np.cos(a+cv*t),0*t],-1)
        co=np.stack([ax-nn*w[:,None],ax+nn*w[:,None]],1).reshape(-1,3); q=grid(k,2); c=np.asarray(cols[r.integers(len(cols))])*r.uniform(.75,1.15); bag.add(co,np.concatenate([q[:,:3],q[:,[0,2,3]]]),np.repeat((c[None]*(.6+.5*t[:,None])),2,0))
def ground_scene(g):
    moss=[.56,.70,.85,1.0][g]; r=np.random.default_rng(5)
    xs=np.linspace(-2.05,2.05,560); X,Y=np.meshgrid(xs,xs,indexing='ij'); Z=height(X,Y); P=np.stack([X,Y,0*X],-1).reshape(-1,3); N=vnoise(P,3,1.7,5).reshape(X.shape); Z=Z+np.where(Z>0,.05,.045)*N
    q=grid(560,560); obj('ground',np.stack([X,Y,Z],-1).reshape(-1,3),q,groundmat(moss))
    rm=rockmat('rock',moss*.95); wm=rockmat('under',.0)
    # shoreline boulders: grouped in odd numbers, never evenly spaced
    pts=[]
    for a in np.linspace(0,2*math.pi,900):
        d=np.array([math.cos(a),math.sin(a)]); lo,hi=.6,2.6
        for _ in range(22): 
            mi=(lo+hi)/2; 
            if shore(*(d*mi))>0: lo=mi
            else: hi=mi
        pts.append(d*lo)
    pts=np.array(pts); seg=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(pts,axis=0).T))]); tot=seg[-1]; s=0;k=0
    while s<tot-.12:
        big=r.random(); R=.10+.17*big**1.6 if k%4 else .22+.12*r.random(); i=np.searchsorted(seg,s+R*.8); i=min(i,899); x,y=pts[i]; nrm=pts[i]/np.linalg.norm(pts[i])
        rock(x+nrm[0]*r.uniform(-.02,.08),y+nrm[1]*r.uniform(-.02,.08),R,100+k,rm,z=.0+R*.10,flat=r.uniform(.5,.75)); s+=R*r.uniform(1.35,1.75); k+=1
        if r.random()<.55: t=r.uniform(.09,.16); rock(x-nrm[0]*(R+.05)+r.normal()*.05,y-nrm[1]*(R+.05)+r.normal()*.05,t,300+k,wm,z=-.10-.1*r.random(),flat=.6,n=4)
    for x,y,R,sd in((-1.45,.62,.20,501),(1.42,-.80,.22,502),(.98,-1.52,.17,503),(-.62,1.55,.21,504),(1.55,.98,.2,505),(-1.55,-1.12,.19,506)): rock(x,y,R,sd,rm,z=.06,flat=.7)
    # an old accent stone that reaches the surface, and sunken boulders
    for x,y,R,z,sd in((-.98,-.18,.17,-.33,601),(.35,.95,.22,-.46,602),(.95,.42,.17,-.42,603),(.18,-1.05,.25,-.46,604),(-.55,-.98,.16,-.36,605),(1.12,-.35,.15,-.36,606),(-.25,.35,.18,-.58,607),(.62,-.28,.14,-.60,608)): rock(x,y,R,sd,wm,z=z,flat=.55,n=4)
    # pebbles on the bed and between the rocks
    vs=[]
    for i in range(14):
        p,f=boulder(700+i,3,9,7); me=bpy.data.meshes.new('peb'); me.from_pydata((p*np.array([1,.78,.5])).tolist(),[],f.tolist()); me.polygons.foreach_set('use_smooth',np.ones(len(f),bool)); vs.append(me)
    pm=M('peb'); p,z,nz=pm.geo(); oi=pm.n('ShaderNodeObjectInfo').outputs['Random']; c=pm.ramp(oi,[(0,'#3B4143'),(.3,'#6B6D67'),(.55,'#8F8A7A'),(.75,'#6A5A49'),(.9,'#B3AC99'),(1,'#4C5557')]); c=pm.mix(c,pm.ramp(pm.noise(30,5,.7,p),[(.3,.6),(.7,1.1)]),1.,'MULTIPLY'); pm.l(pm.water(c,z),pm.b.inputs['Base Color']); pm.b.inputs['Roughness'].default_value=.55
    for v in vs: v.materials.append(pm.m)
    n=0
    while n<5200:
        x,y=r.uniform(-1.85,1.85,2); d=float(shore(x,y))
        if d<-.10 or (d>.30 and r.random()>.62): continue
        s=(.014+.030*r.random()**2.2)*(1.25 if d<.25 else 1); o=bpy.data.objects.new('p',vs[r.integers(14)]); o.location=(x,y,float(height(np.array(x),np.array(y)))+s*.2+.01); o.scale=(s,s,s); o.rotation_euler=(r.normal()*.2,r.normal()*.2,r.random()*6.28); bpy.context.collection.objects.link(o); n+=1
    lantern()
def lantern():
    m=M('lan'); p,z,nz=m.geo(); a=m.noise(7,8,.65,p); b=m.noise(60,5,.7,p); c=m.ramp(a,[(.3,'#4E504D'),(.5,'#74736B'),(.7,'#98948A')]); c=m.mix(c,m.ramp(b,[(.35,'#444444'),(.65,'#BBBBBB')]),.4,'OVERLAY'); k=m.ramp(m.noise(6,7,.65,p),[(.50,0.),(.60,1.)]); c=m.mix(c,'#3D5220',m.math('MULTIPLY',k,.8))
    if SNOW: c=m.mix(c,'#EFF4F7',m.ramp(m.math('ADD',nz,m.math('MULTIPLY',a,.4)),[(.85,0.),(.98,1.)]))
    m.l(c,m.b.inputs['Base Color']); m.b.inputs['Roughness'].default_value=.8; m.bump(m.math('ADD',b,a),.5,.02)
    # yukimi-gata: wide hexagonal roof with a soft curve, raised ridges and a jewel on top
    na,nr=6*20,26; th=np.linspace(0,2*math.pi,na+1)[:-1]+.20; q=np.linspace(0,1,nr); T,Q=np.meshgrid(th,q,indexing='ij'); s6=np.mod(T-.20,math.pi/3)-math.pi/6; hexr=1/np.cos(s6)*math.cos(math.pi/6); R=.315*Q*(hexr*Q+(1-Q))*(1+.015*(np.abs(s6)/(math.pi/6))**4*Q**3)
    ridge=np.exp(-((np.abs(s6)-math.pi/6)/.055)**2)*.016*np.clip(Q*3,0,1)*(1-.3*Q); Z=.40+.13*(1-Q)**1.1+.020*Q**6*(np.abs(s6)/(math.pi/6))**2+ridge
    co=np.stack([R*np.cos(T),R*np.sin(T),Z],-1).reshape(-1,3); i,j=np.meshgrid(np.arange(na),np.arange(nr-1),indexing='ij'); A=(i*nr+j).ravel();B=(((i+1)%na)*nr+j).ravel(); f=np.stack([A,B,B+1,A+1],1)[:,::-1]
    low=co.copy(); low[:,2]-=.06; n=len(co); o=obj('roof',np.concatenate([co,low]),np.concatenate([f,f[:,::-1]+n,np.stack([np.arange(na)*nr+nr-1,((np.arange(na)+1)%na)*nr+nr-1,((np.arange(na)+1)%na)*nr+nr-1+n,np.arange(na)*nr+nr-1+n],1)]),m.m); o.location=(*LAN,0); o.name='roof'
    v,f=ico(4); w=v*np.array([.060,.060,.066]); w[:,2]+=np.clip(v[:,2],0,1)**6*.022
    for (sx,zz,co) in((1,.60,w),(1,.545,v*np.array([.105,.105,.032])),(1,.05,v*np.array([.23,.23,.08]))): o=obj('jewel',co,f,m.m); o.location=(*LAN,zz)
    a=np.linspace(0,2*math.pi,7)
    for i in range(6):
        x,y=.135*math.cos(a[i]),.135*math.sin(a[i]); bpy.ops.mesh.primitive_cylinder_add(radius=.024,depth=.28,location=(LAN[0]+x,LAN[1]+y,.23)); bpy.context.object.data.materials.append(m.m)
# seasons: maple, cherry, pads, lilies, ferns, grass, iris, drifting things
SE=['winter','plum','sakura','spring','rains','summer','autumn','koyo']
def over_scene(se,g):
    r=np.random.default_rng(77); lv=Bag(); wd=Bag(); fl=Bag(); pd=Bag(); cm=Bag(); den=[.62,.78,.92,1.06][g]
    bark=srgb('#54483C'); si=SE.index(se)
    mc={'winter':(['#A8281E','#8E2A1C','#B5482A'],.13,.86),'plum':None,'sakura':(['#B5502E','#C9703A','#A9A24A','#8FA545'],.45,.72),'spring':(['#8DAF3F','#A3BE4E','#769E38','#B9C35A'],.95,.95),'rains':(['#5E8F32','#6F9E3A','#4C7D2C','#83AB46'],1,1),'summer':(['#4B7D2B','#5C8D33','#3E6E27','#76A040'],1.05,1.02),'autumn':(['#C9742A','#D9962F','#B24A22','#93953A','#CC5A26'],.98,1),'koyo':(['#B3261C','#C93A20','#9A1B1A','#D2562A','#C22F1E'],.78,1)}[se]
    # maple: tiers of foliage reaching in from the top right corner
    rb=np.random.default_rng(31); tips=[]
    for (p0,a,ln) in(((2.05,1.30,.95),2.95,1.28),((1.70,2.05,1.0),-2.15,1.25),((2.05,.62,.8),2.75,.92),((2.0,1.85,1.1),-2.55,1.35)):
        b=branch(rb,p0,a,ln*(.86+.10*g*.6),14,.10,-.10); tube(wd,b,.026,.006,bark)
        for i in range(3,15):
            for sd in(-1,1):
                if rb.random()<.85: 
                    t=branch(rb,b[i],a+sd*rb.uniform(.5,1.1),rb.uniform(.16,.42)*(1-.3*i/14),6,.16,-.05); tube(wd,t,.0075,.002,bark*1.1,6); tips+=t[2:]
        tips+=b[7:]
    if mc:
        cols=[srgb(c) for c in mc[0]]; T=np.array(tips); n=int(640*mc[1]*den)
        for i in range(n): 
            p=T[r.integers(len(T))]+r.normal(size=3)*np.array([.050,.050,.045]); s=r.uniform(.060,.098)*mc[2]; maple(lv,*p,s,r.random()*6.28,cols[r.integers(len(cols))]*r.uniform(.8,1.2),r)
    # cherry: a slender branch from the lower left
    rc=np.random.default_rng(8); ct=[]
    for(p0,a,ln) in(((-2.05,-1.15,.75),-.18,1.05),((-1.75,-2.05,.85),.92,1.15)):
        b=branch(rc,p0,a,ln*(.80+.09*g),13,.13,-.04); tube(wd,b,.022,.005,srgb('#4A3A36'))
        for i in range(3,14):
            for sd in(-1,1):
                if rc.random()<.7: t=branch(rc,b[i],a+sd*rc.uniform(.4,1.),rc.uniform(.12,.32),5,.15,.0); tube(wd,t,.006,.002,srgb('#5A4642'),6); ct+=t[1:]
        ct+=b[6:]
    C=np.array(ct)
    if se in('sakura','plum'):
        for i in range(int((235 if se=='sakura' else 62)*den)):
            p=C[r.integers(len(C))]+r.normal(size=3)*np.array([.034,.034,.03]); a,b=('#F2C3CF','#FBEAEE') if se=='sakura' else ('#B93A5C','#E27A95'); petals(fl,*p,r.uniform(.034,.046)*(1 if se=='sakura' else .72),r,srgb(a),srgb(b),((5,1.,.30),),.46,'#B8496A',.22)
    if se in('spring','rains','summer','autumn','koyo'):
        cc={'spring':['#7FA544','#8DB04A'],'rains':['#4F7F33','#5F8E3C'],'summer':['#45752E','#54843A'],'autumn':['#A9642B','#7F8A38','#C0852F'],'koyo':['#A8432A','#B8662C']}[se]
        for i in range(int({'spring':200,'rains':230,'summer':240,'autumn':150,'koyo':34}[se]*den)):
            p=C[r.integers(len(C))]+r.normal(size=3)*.03; L=r.uniform(.05,.085); u,v=np.meshgrid(np.linspace(0,1,8),np.linspace(-1,1,5),indexing='ij'); w=.27*np.sin(u**.85*math.pi)**.8*(1-.25*u)+.004
            q=np.stack([u,v*w,-.25*u**2+.35*np.abs(v)*w],-1).reshape(-1,3)*L; h=grid(8,5); c=srgb(cc[r.integers(len(cc))])*r.uniform(.8,1.2); k=np.repeat(c[None],40,0)*(1+.35*(np.abs(v.ravel())<.1)[:,None]); lv.add(q@rot(r.random()*6.28,r.normal()*.3,r.normal()*.4).T+p,np.concatenate([h[:,:3],h[:,[0,2,3]]]),k)
    # water lilies: two loose families; they keep their place from year to year
    P=[(1.02,-.42,.165),(1.27,-.20,.12),(.78,-.60,.115),(-.82,-.72,.15),(-1.08,-.50,.115),(1.20,-.66,.095),(-.60,-.94,.10),(.98,-.12,.09),(-1.12,-.84,.085),(1.33,.06,.08),(-.86,-.45,.075),(.60,-.84,.08),(-.40,-.76,.07)]
    ns={'winter':.0,'plum':.0,'sakura':.35,'spring':.6,'rains':.85,'summer':1.,'autumn':.8,'koyo':.42}[se]; n=int(round([5,8,11,13][g]*ns)); sc={'sakura':.55,'spring':.78,'koyo':.85}.get(se,1.)*[.86,.95,1.03,1.1][g]
    if se in('winter','plum') : n=2 if g>0 else 1; sc=.6
    age={'winter':1.2,'plum':.9,'autumn':.6,'koyo':1.1}.get(se,.12)
    for i,(x,y,R) in enumerate(P[:n]): pad(pd,x,y,R*sc,i*2.4+.7,np.random.default_rng(900+i),age)
    if se in('rains','summer'):
        F=[(1.13,-.53,.105,0),(-.95,-.66,.092,1),(.90,-.27,.085,1),(-.70,-.55,.075,0),(1.30,-.40,.075,0)]
        for x,y,R,k in F[:([1,2,3,4] if se=='summer' else [0,1,2,2])[g]]: petals(fl,x,y,.02,R,r,srgb('#F6E9E6' if k else '#E79DB0'),srgb('#FFFDF8' if k else '#F7D3DB'),wid=.26)
    # ferns, hakone grass, iris at the banks
    fc={'winter':'#4C5B2A','plum':'#55662C','sakura':'#7E9E3C','spring':'#6E9A36','rains':'#4F8230','summer':'#46772C','autumn':'#7F8434','koyo':'#8A6E32'}[se]; fs=[.72,.84,.95,1.05][g]*(.78 if si<2 else 1)
    for i,(x,y,s) in enumerate([(-1.62,.86,.30),(-.78,1.62,.27),(1.60,-1.20,.32),(1.12,-1.66,.29),(-1.68,-.78,.24),(1.72,.36,.22),(.30,1.74,.20)][:[4,5,6,7][g]]): fern(lv,x,y,.13,s*fs,r,srgb(fc),n=11 if si>1 else 8)
    gc={'winter':['#A08B5A','#8C7A4C'],'plum':['#A08B5A','#7F8A45'],'sakura':['#9DB24A','#B5C05C'],'spring':['#98B544','#B6C45A'],'rains':['#7FA53C','#A5BC50'],'summer':['#7A9F3A','#9DB648'],'autumn':['#B39A48','#94963C'],'koyo':['#B98E44','#A8733A']}[se]; gc=[srgb(c) for c in gc]
    for i,(x,y,s,a) in enumerate([(-1.60,.28,.30,.1),(-.30,1.70,.28,-1.5),(1.70,-.62,.30,3.0),(.55,-1.72,.26,1.6),(-1.02,-1.70,.28,1.3),(1.42,-1.42,.30,2.4),(-1.05,1.60,.24,-1.2)][:[4,5,6,7][g]]): tuft(lv,x,y,.10,s*fs,r,gc,int(70*den),1.05,a)
    ic=[srgb(c) for c in(['#5F8B3A','#6F9A45'] if si in(2,3,4,5) else ['#8A7C48','#7B7F40'])]
    if si>1:
        for x,y in((1.50,-.98),(1.36,-1.12),(-1.42,-1.32)): tuft(lv,x,y,.06,.30*fs,r,ic,16,.62)
    if se in('rains','spring') and g>0:
        for x,y in[(1.40,-.98),(1.28,-1.08),(1.46,-1.16),(-1.33,-1.26),(1.56,-.90)][:g+2]: petals(fl,x+r.normal()*.02,y,.30,.068,r,srgb('#4B3A8C'),srgb('#7C6BC4'),((3,1.,.1),(3,.7,.9)),.42,'#E9C64A')
    # an evergreen camellia in the lower right corner: it flowers in the cold months
    rk=np.random.default_rng(55); nl=int(150*[.75,.88,1,1.1][g])
    for i in range(nl):
        a=rk.random()*6.28; q=.52*rk.random()**.6; x,y,z=1.66+q*math.cos(a),-1.70+q*.92*math.sin(a),.30+.42*(1-(q/.55)**2)+rk.normal()*.03; L=rk.uniform(.095,.135); u,v=np.meshgrid(np.linspace(0,1,9),np.linspace(-1,1,5),indexing='ij'); w=.25*np.sin(u**.9*math.pi)**.75*(1-.2*u)+.004
        p=np.stack([u,v*w,-.22*u**2+.40*np.abs(v)*w],-1).reshape(-1,3)*L; h=grid(9,5); c=srgb(['#2F5226','#274820','#3A602B'][rk.integers(3)])*rk.uniform(.8,1.2); k=np.repeat(c[None],45,0)*(1+.5*(np.abs(v.ravel())<.1)[:,None]); cm.add(p@rot(rk.random()*6.28,rk.normal()*.25,rk.normal()*.3).T+(x,y,z),np.concatenate([h[:,:3],h[:,[0,2,3]]]),k)
    if se in('winter','plum','koyo'):
        F=[(1.42,-1.42,.60),(1.68,-1.62,.76),(1.30,-1.66,.55),(1.62,-1.32,.58),(1.50,-1.72,.68),(1.75,-1.45,.66)][:{'winter':[3,4,5,6],'plum':[2,3,4,5],'koyo':[1,1,2,2]}[se][g]]
        for x,y,z in F: petals(fl,x,y,z,.085,rk,srgb('#A3121F'),srgb('#C92A33'),((6,1.,.22),(5,.80,.62)),.50,'#F0C244',.10)
        for x,y in[(.86,-1.02),(1.10,-.74)][:{'winter':2,'plum':2,'koyo':0}[se]]: petals(fl,x,y,.012,.070,rk,srgb('#A3121F'),srgb('#C92A33'),((6,1.,.18),(5,.78,.55)),.50,'#F0C244',.10)
    # drifting leaves and petals on the water
    rd=np.random.default_rng(400); cnt={'winter':11,'plum':6,'sakura':46,'spring':16,'rains':3,'summer':3,'autumn':15,'koyo':34}[se]; k=0
    while k<cnt:
        x,y=rd.uniform(-1.4,1.4,2); w=float(shore(x,y))
        if w<.10 or (w>.45 and rd.random()<.62): continue
        k+=1
        if se in('sakura','spring','plum'):
            u,v=np.meshgrid(np.linspace(0,1,7),np.linspace(-1,1,5),indexing='ij'); ww=.36*np.sin(u**.8*math.pi*.95)**.7+.02; q=np.stack([u*(1-.18*(1-np.abs(v))*u**6),v*ww,.12*v*v],-1).reshape(-1,3)*rd.uniform(.028,.040); h=grid(7,5); lv.add(q@rot(rd.random()*6.28).T+(x,y,.012),np.concatenate([h[:,:3],h[:,[0,2,3]]]),srgb('#F6DCE2' if se!='plum' else '#D8839A')*rd.uniform(.9,1.05))
        else: maple(lv,x,y,.016,rd.uniform(.045,.070),rd.random()*6.28,srgb({'autumn':['#C46A28','#A93C20','#C99232'],'koyo':['#B3261C','#C93A20','#D2562A','#8E1F1A'],'winter':['#A92C1E','#B8482A','#8A4A2A']}.get(se,['#7A4A2A','#8C5A30','#84502C'])[k%3])*rd.uniform(.85,1.15),rd,.05)
    lm=leafmat('leaf'); 
    cm.done('camellia',leafmat('cam',.30,.12,.6)); lv.done('leaves',lm,False); wd.done('wood',leafmat('bark',.85,0.,.2)); fl.done('flowers',leafmat('petal',.5,.45,.3)); pd.done('pads',leafmat('pad',.46,.10,.4))
def lights(kind):
    sc=bpy.context.scene
    for o in [o for o in bpy.data.objects if o.type=='LIGHT']: bpy.data.objects.remove(o)
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; bg=w.node_tree.nodes['Background']; bg.inputs[1].default_value=1. if kind=='sky' else 0.; bg.inputs[0].default_value=(1,1,1,1)
    if kind in SUNS:
        d,e,a=SUNS[kind]; l=bpy.data.lights.new('s','SUN'); l.energy=e; l.angle=math.radians(a); o=bpy.data.objects.new('s',l); from mathutils import Vector; o.rotation_euler=Vector(d).to_track_quat('Z','Y').to_euler(); bpy.context.collection.objects.link(o)
    if kind=='lamp':
        for i in range(6):
            a=.2+math.pi/6+i*math.pi/3; l=bpy.data.lights.new('l','SPOT'); l.energy=9 if True else 0; l.spot_size=2.5; l.spot_blend=1; l.shadow_soft_size=.06; o=bpy.data.objects.new('l',l); o.location=(LAN[0]+.17*math.cos(a),LAN[1]+.17*math.sin(a),.30)
            from mathutils import Vector; o.rotation_euler=Vector((-math.cos(a),-math.sin(a),.10)).to_track_quat('Z','Y').to_euler(); bpy.context.collection.objects.link(o)
        l=bpy.data.lights.new('l','POINT'); l.energy=5; l.shadow_soft_size=.08; o=bpy.data.objects.new('l',l); o.location=(*LAN,.26); bpy.context.collection.objects.link(o)
def setup(spp,transparent,px=PX):
    sc=bpy.context.scene; sc.render.engine='CYCLES'; c=sc.cycles; c.samples=spp; c.use_denoising=True; c.use_adaptive_sampling=True; c.adaptive_threshold=.04; c.max_bounces=4; c.diffuse_bounces=2; c.caustics_reflective=False; c.caustics_refractive=False; c.sample_clamp_indirect=4
    sc.render.film_transparent=transparent; sc.render.resolution_x=int(VW*px); sc.render.resolution_y=int(VH*px); sc.view_settings.view_transform='Raw'; sc.render.image_settings.file_format='OPEN_EXR'; sc.render.image_settings.color_mode='RGBA'; sc.render.image_settings.color_depth='16'; sc.render.use_persistent_data=True
    cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=VW; o=bpy.data.objects.new('c',cam); o.location=(0,0,8); bpy.context.collection.objects.link(o); sc.camera=o
KINDS=['sky','day','dawn','dusk','lamp']
def run(what,out,spp=40,px=PX,kinds=KINDS,**k):
    bpy.ops.wm.read_factory_settings(use_empty=True); _ico.clear()
    (ground_scene if what=='ground' else over_scene)(**k); setup(spp,what!='ground',px)
    for q in kinds:
        f=f'{out}_{q}.exr'
        if os.path.exists(f): continue
        lights(q); bpy.context.scene.render.filepath=f; t=time.time(); bpy.ops.render.render(write_still=True); print('DONE',f,round(time.time()-t,1),flush=True)
