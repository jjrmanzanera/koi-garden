"""Koi Garden — koi modelled as lofted meshes on a flexible spine, path traced in Cycles. Original code."""
import bpy,numpy as np,sys,os,cv2,math,time,json
import koitex as K
L=4.0 # body length in units, snout to tail tip
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def width(s,age):
    k=np.array([0,.012,.03,.06,.10,.16,.23,.32,.42,.52,.62,.72,.80,.86,1.0])
    w=np.array([.006,.030,.045,.060,.073,.086,.095,.099,.096,.086,.069,.048,.033,.026,.020])
    f=np.interp(s,k,w); 
    from numpy import convolve
    young=np.interp(s,[0,.1,.25,.5,.8,1],[1,.97,.86,.78,.86,1]); return f*(young+(1.08-young)*age)
def spine(bend,phase,amp,n=81,tail=1.0):
    s=np.linspace(0,1,n); 
    th=bend*(s-.32)*np.where(s<.32,.7,1.25)+amp*(.10+1.5*np.clip(s-.2,0,1)**1.35)*np.sin(2*np.pi*(1.05*s-phase))
    i0=int(.32*(n-1)); th-=th[i0]
    d=np.stack([-np.cos(th),-np.sin(th)],1); ds=1/(n-1)
    p=np.concatenate([[[0,0]],np.cumsum((d[1:]+d[:-1])/2*ds,0)]); p-=p[i0]
    return s,p,th
def at(sp,s0):
    s,p,th=sp; return np.array([np.interp(s0,s,p[:,0]),np.interp(s0,s,p[:,1])]),np.interp(s0,s,th)
def img(name,arr,noncolor=False):
    h,w=arr.shape[:2]; a=np.ones((h,w,4),np.float32); a[...,:arr.shape[2]]=arr
    if not noncolor: # sRGB values to linear, stored as float
        c=a[...,:3]; a[...,:3]=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    im=bpy.data.images.new(name,w,h,alpha=True,float_buffer=True,is_data=True); im.pixels.foreach_set(a[::-1].ravel()); im.update(); return im
def mesh(name,co,uv_grid,nu,nv,mat):
    me=bpy.data.meshes.new(name); f=[]; 
    for i in range(nu-1):
        for j in range(nv-1): f.append((i*nv+j,i*nv+j+1,(i+1)*nv+j+1,(i+1)*nv+j))
    me.from_pydata(co.tolist(),[],f); ul=me.uv_layers.new(name='uv')
    idx=np.array([l.vertex_index for l in me.loops]); ul.data.foreach_set('uv',uv_grid[idx].astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool)); me.materials.append(mat); me.update()
    o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); return o
def body(sp,age,mat,n=121,m=49):
    ss=np.concatenate([np.linspace(0,.08,25)**1.0,np.linspace(.08,.86,n-24)[1:],.86+.045*np.sin(np.linspace(0,np.pi/2,12))[1:]]);n=len(ss)
    co=[];uv=[]
    for s in ss:
        c,th=at(sp,s); w=width(s,age)*(1 if s<=.86 else max(.02,math.sqrt(max(0,1-((s-.86)/.0452)**2)))); h=w*np.interp(s,[0,.1,.3,.8,1],[.75,.95,1.12,1.35,1.4])
        nrm=np.array([np.sin(th),-np.cos(th)])*-1
        for j in range(m):
            v=-1+2*j/(m-1); a=v*math.radians(104); x=math.sin(a)*w
            z=math.cos(a)*h*(1+.0)
            q=c+nrm*x; co.append((q[0]*L,q[1]*L,z*L)); uv.append((np.clip(s/.9,0.001,.999),(math.sin(np.clip(a,-math.pi/2,math.pi/2))*.985+1)/2))
    return mesh('body',np.array(co),np.array(uv),n,m,mat)
def fin(name,mat,fn,nu=22,nv=26):
    co=[];uv=[]
    for i in range(nu):
        for j in range(nv):
            u,v=i/(nu-1),j/(nv-1); co.append(tuple(c*L for c in fn(u,v))); uv.append((u,v))
    return mesh(name,np.array(co),np.array(uv),nu,nv,mat)
def loc(sp,s,x,z):
    c,th=at(sp,s); n=np.array([-np.sin(th),np.cos(th)]); q=c+n*x; return (q[0],q[1],z)
def build(var,seed,age,bend,phase,amp,sway=0.):
    clear(); col,H,R,M,fc,fd=K.skin(var,seed,age); sp=spine(bend,phase,amp)
    # materials
    def nodes(name):
        m=bpy.data.materials.new(name); m.use_nodes=True; return m,m.node_tree,m.node_tree.nodes['Principled BSDF']
    ms,t,b=nodes('skin'); 
    ti=t.nodes.new('ShaderNodeTexImage'); ti.image=img('c',col); t.links.new(ti.outputs[0],b.inputs['Base Color'])
    tp=t.nodes.new('ShaderNodeTexImage'); tp.image=img('p',np.dstack([H*.5+.5,R,M]),True); sx=t.nodes.new('ShaderNodeSeparateColor'); t.links.new(tp.outputs[0],sx.inputs[0])
    bp=t.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.55; bp.inputs['Distance'].default_value=.035; t.links.new(sx.outputs[0],bp.inputs['Height']); t.links.new(bp.outputs[0],b.inputs['Normal'])
    t.links.new(sx.outputs[1],b.inputs['Roughness']); t.links.new(sx.outputs[2],b.inputs['Metallic'])
    b.inputs['Subsurface Weight'].default_value=.12; b.inputs['Subsurface Radius'].default_value=(.10,.04,.025); b.inputs['Coat Weight'].default_value=.35; b.inputs['Coat Roughness'].default_value=.18
    mf,t,b=nodes('fin'); fi=img('f',K.fin_tex(seed,fc,fd,var)); ti=t.nodes.new('ShaderNodeTexImage'); ti.image=fi; t.links.new(ti.outputs[0],b.inputs['Base Color']); t.links.new(ti.outputs[1],b.inputs['Alpha']); b.inputs['Roughness'].default_value=.4
    tr=t.nodes.new('ShaderNodeBsdfTranslucent'); t.links.new(ti.outputs[0],tr.inputs[0]); 
    body(sp,age,ms)
    fl=1.0+.12*age
    # pectorals: rounded fans that open and fold with the stroke
    for sd in(-1,1):
        op=math.radians(38+ (10*math.sin(2*math.pi*phase+ (0 if sd>0 else 1.2))) + sd*bend*10+sway)
        def f(u,v,sd=sd,op=op):
            a=op-math.radians(26)+math.radians(66)*v; ln=.146*fl*(1-.42*(v-.32)**2*2.2)*(.9+.1*math.sin(v*math.pi)); r=.004+ln*u
            c,th=at(sp,.235); w=float(width(.235,age))*.86; base=.03*(v-.5)
            x=w+r*math.sin(a); y=-r*math.cos(a)+-base  # x outwards, y backwards
            n=np.array([-math.sin(th),math.cos(th)])*sd; d=np.array([math.cos(th),math.sin(th)])
            q=c+n*x+d*y; return (q[0],q[1],.004-.03*u*u+.006*math.sin(v*9))
        fin('pec',mf,f)
        op2=math.radians(24+sd*bend*8)
        def g(u,v,sd=sd,op=op2):
            a=op-math.radians(18)+math.radians(46)*v; r=.008+.075*fl*u*(1-.5*(v-.35)**2*2)
            c,th=at(sp,.53); w=float(width(.53,age))*.80
            n=np.array([-math.sin(th),math.cos(th)])*sd; d=np.array([math.cos(th),math.sin(th)])
            q=c+n*(w+r*math.sin(a))-d*(r*math.cos(a)); return (q[0],q[1],-.02-.02*u)
        fin('pel',mf,g)
    # dorsal: a soft sail that leans to the outer side of the turn
    lean=.55*(1 if (bend+.3*math.sin(2*math.pi*phase))>=0 else -1)
    def dor(u,v):
        s=.40+.30*v+.055*u; h=float(width(s,age))*np.interp(s,[0,.1,.3,.8,1],[.75,.95,1.12,1.35,1.4])
        up=.062*fl*(1-.62*v)*u*(1-.15*math.cos(v*40)*u*.3); return loc(sp,s,lean*up*1.0,h*.985+up*.62)
    fin('dor',mf,dor,14,40)
    # tail: two lobes, rolled so the fork reads from above
    s1=.815; roll=.62
    def tail(u,v):
        q=2*v-1; aq=abs(q); ln=(.115+.095*aq**1.4)*fl; 
        s=s1+ln*u*(1-.10*aq); spread=(.016+(.112*fl)*max(0,u-.12)**.95)*q
        c,th=at(sp,min(s,1.)); ex=max(0,s-1.); d=np.array([-math.cos(th),-math.sin(th)]); n=np.array([-math.sin(th),math.cos(th)])
        z=spread*math.sin(roll)*.55; x=spread*math.cos(roll*.55)*.82+.018*u*u*math.sin(2*math.pi*(phase+.15)); p=c+d*ex+n*x; return (p[0],p[1],.012+z)
    fin('tail',mf,tail,26,40)
    # eyes and barbels
    me,t,b=nodes('eye'); b.inputs['Base Color'].default_value=(.012,.012,.014,1); b.inputs['Roughness'].default_value=.08
    mr,t,b=nodes('iris'); b.inputs['Base Color'].default_value=(.20,.15,.08,1); b.inputs['Roughness'].default_value=.25
    for sd in(-1,1):
        q=loc(sp,.082,sd*float(width(.082,age))*.93,float(width(.082,age))*.30)
        for r,mm,dz in((.0092,mr,0),(.0076,me,.0030)):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=r*L,location=[(q[0])*L,(q[1])*L,(q[2]+dz)*L],segments=20,ring_count=12); o=bpy.context.object; o.data.materials.append(mm)
            for p in o.data.polygons:p.use_smooth=True
        cu=bpy.data.curves.new('b','CURVE'); cu.dimensions='3D'; cu.bevel_depth=.0022*L; spn=cu.splines.new('POLY'); pts=[loc(sp,.012,sd*.020,.0),loc(sp,.012-.008,sd*.036,-.004),loc(sp,.012+.004,sd*.050,-.01)]; spn.points.add(2)
        for i,p in enumerate(pts): spn.points[i].co=(p[0]*L,p[1]*L,p[2]*L,1); spn.points[i].radius=1-.35*i
        bo=bpy.data.objects.new('b',cu); bpy.context.collection.objects.link(bo); cu.materials.append(ms)
PX=400 # pixels for one body length
CW,CH=1.26,.90
def setup(spp=48):
    sc=bpy.context.scene; sc.render.engine='CYCLES'; c=sc.cycles; c.samples=spp; c.use_denoising=True; c.use_adaptive_sampling=True; c.adaptive_threshold=.03; c.max_bounces=5; c.transparent_max_bounces=12
    sc.render.film_transparent=True; sc.render.resolution_x=int(CW*PX); sc.render.resolution_y=int(CH*PX); sc.view_settings.view_transform='Standard'; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.render.use_persistent_data=False
    cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=CW*L; o=bpy.data.objects.new('c',cam); o.location=(-.13*L,0,10); bpy.context.collection.objects.link(o); sc.camera=o
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; nt=w.node_tree; bg=nt.nodes['Background']
    # soft skylight, brighter overhead: works for any heading
    tc=nt.nodes.new('ShaderNodeTexCoord'); se=nt.nodes.new('ShaderNodeSeparateXYZ'); rp=nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(tc.outputs['Generated'],se.inputs[0]); nt.links.new(se.outputs[2],rp.inputs[0]); nt.links.new(rp.outputs[0],bg.inputs[0])
    e=rp.color_ramp.elements; e[0].position=.35;e[0].color=(.045,.06,.055,1);e[1].position=.95;e[1].color=(1.0,.99,.95,1); bg.inputs[1].default_value=1.15
    l=bpy.data.lights.new('k','AREA'); l.size=3.2; l.energy=330; ob=bpy.data.objects.new('k',l); ob.location=(0,0,7); bpy.context.collection.objects.link(ob)
def shoot(path,*a,spp=48,**k):
    build(*a,**k); setup(spp); bpy.context.scene.render.filepath=path; 
    bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    t=time.time()
    for i,(v,sd,age,b,ph) in enumerate([('kohaku',11,1,.0,.0),('showa',22,1,.9,.5),('yamabuki',33,.0,-.9,.25),('asagi',4,1,0,.5)]):
        shoot(f'/home/claude/build/fish/t{i}.png',v,sd,age,b,ph,.42); print(time.time()-t)
