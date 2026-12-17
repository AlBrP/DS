"""Run in Blender 4.3.2 on FaceSizeBridge/DS_Girl_FaceSizeBridge.blend, in background mode."""
import math
from mathutils import Matrix
from math import pi,sin,cos,radians
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / "FaceSizeBridge" / "DS_Girl_FaceSizeBridge.blend"
target = base / "DS_Girl_LaughPoint.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Laugh Point')
bpy.context.window.scene = sc
sc.render.engine = 'CYCLES'
sc.cycles.use_light_tree = False
sc.cycles.samples = 24
sc.cycles.preview_samples = 4
sc.cycles.max_bounces = 0
sc.cycles.transparent_max_bounces = 32
sc.cycles.filter_width = 1.35
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'Standard'
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = 100
sc.render.image_settings.color_mode = 'RGB'
sc.render.fps = 24
sc.sync_mode = 'FRAME_DROP'
sc.frame_start, sc.frame_end = 1, 144
sc.render.filepath = '//frames/Laugh_'
sc.world = old.world.copy()
sc.world.name = 'Wave | daylight'
next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(.77,.83,.82,1)
# Units in the head drawing, with +h running downwards.
unit = .0018*.233
origin = np.array([0.,0.,742*.0018+766*unit])
axes = np.array([unit,unit,-unit])
def world(x,y,h):
    return origin + axes*np.stack(np.broadcast_arrays(x,y,h),axis=-1)

def reference(p):
    return (p-origin)/axes

def ease(t):
    x = np.clip(t,0.,1.)
    return x*x*(3.-2.*x)

def points(ob):
    m = ob.data
    def read(data):
        p = np.empty((len(data),3),'f')
        data.foreach_get('co',p.ravel())
        return p.astype(float)
    if m.shape_keys:
        basis = read(m.shape_keys.reference_key.data)
        co = basis.copy()
        for k in list(m.shape_keys.key_blocks)[1:]:
            co += (read(k.data)-basis)*k.value
    else:
        co = read(m.vertices)
    return reference(co+np.array(ob.location))

def collection(n):
    c = bpy.data.collections.new(n)
    sc.collection.children.link(c)
    return c

def attach(ob,parent):
    ob.parent = parent
    ob.matrix_parent_inverse = parent.matrix_world.inverted()

controls = collection("00  |  动作控制")
def control(n,pos,parent=None):
    ob = bpy.data.objects.new(n,None)
    controls.objects.link(ob)
    ob.empty_display_type = 'CIRCLE'
    ob.empty_display_size = .036
    ob.location = pos
    if parent:
        attach(ob,parent)
    bpy.context.view_layer.update()
    return ob

body = control('01  |  腰背起伏', (0,0,.945))
cervical = control('02a  |  颈根', (0,0,.0018*(957.-232.5)),body)
head = control('02  |  歪头 · 目光 · 微笑',world(0,0,708),cervical)
hair = control('03  |  发尾跟随',world(0,12,458),head)
crest = control('04  |  呆毛回弹',world(1,-60,154),head)
fins = {s:control('05  |  耳鳍 '+str(s),world(s*211,6,525),head) for s in [-1,1]}
for name in ('眯眼','眨眼','微笑','抬眉','唇间'):
    head[name] = 0.
    head.id_properties_ui(name).update(min=0.,max=1.,default=0.,precision=3)

def drive(channel,attr,prop,expr='v'):
    d=channel.driver_add(attr).driver
    d.type='SCRIPTED'
    v=d.variables.new()
    v.name='v'
    v.type='SINGLE_PROP'
    v.targets[0].id=head
    v.targets[0].data_path='rotation_euler[1]' if prop=='侧倾' else '["'+prop+'"]'
    d.expression=expr

def morph(ob,p,new,prop,label=None,expr='v'):
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis',from_mix=False)
    k=ob.shape_key_add(name=label or prop,from_mix=False)
    b=np.empty(p.shape,dtype='f')
    k.relative_key.data.foreach_get('co',b.ravel())
    b+=(new-p)*axes
    assert np.isfinite(b).all()
    k.data.foreach_set('co',b.ravel())
    drive(k,'value',prop,expr)

# The acting scene has separate transforms, facial meshes and shape keys.
# Share static meshes with the original scenes, including hair and wardrobe.
actors={}
collar_hair=('Temple | layered sweep.002','Temple seam | layered sweep.004',
             'Temple seam | layered sweep.005')
for group in sorted(bpy.data.collections['DS  |  Character'].children,key=lambda g:g.name):
    idx=int(group.name[:2])
    dst=collection('Act  |  '+group.name)
    for src in group.objects:
        name=src.name
        ob=src.copy()
        ob.name='Act  |  '+name
        dst.objects.link(ob)
        actors[name]=ob
        # Take a clean snapshot of the approved pose on independent acting meshes.
        if idx in (1,2,9) or src.data.shape_keys or name in collar_hair:
            pose_points=points(src) if src.data.shape_keys else None
            ob.data=src.data.copy()
            ob.data.name='Act  |  '+name
            if pose_points is not None:
                ob.shape_key_clear()
                loc=(origin+pose_points*axes-ob.location[:]).astype('f')
                ob.data.vertices.foreach_set('co',loc.ravel())
                ob.data.update()
        for mod in ob.modifiers:
            if mod.name.startswith("Ink |"):
                mod.thickness*=.81 if idx!=9 else .85
        if idx==9 and name.startswith('Hand'):ob.modifiers[0].levels=2
        if idx==1:
            parent=body if name=='Neck' else head
        elif idx==2: parent=head
        elif idx==3:
            parent=hair if name.startswith('Nape') else head
        elif idx==4: parent=crest if name.startswith('Whorl') else head
        elif idx==5: parent=fins[1 if ob.location.x>0 else -1]
        elif idx in (6,7,8,9): parent=body
        else: parent=None
        if parent: attach(ob,parent)

face=actors['Head | cheek planes & nose']
for ob in actors.values():
    keys=ob.data.shape_keys
    if keys and keys.animation_data:
        for curve in keys.animation_data.drivers:
            for var in curve.driver.variables:
                for t in var.targets:
                    if t.id == bpy.data.objects['Head | cheek planes & nose'].data.shape_keys:
                        t.id=face.data.shape_keys
bpy.context.view_layer.update()
# Two joint chain. The neck rotates at the shirt, the skull tips above
# the jaw. The head has no animated translation relative to the neck.
neck=actors['Neck']
def deform_neck():
    p=points(neck)
    h=215.+.233*(p[:,2]-766.)
    # The upper shaft is straight, with a shallow ease into the neckline.
    dist=np.maximum(232.5-h,0.)
    dist=np.where(dist<7.,dist*dist/14.,dist-3.5)
    # Keep horizontal sections of the neck round throughout the motion.
    neck.shape_key_add(name='Basis',from_mix=False)
    pts=np.empty((len(p),3),'f')
    neck.data.vertices.foreach_get('co',pts.ravel())
    for axis,rot,label in [(0,1,'颈部侧倾'),(1,0,'颈部俯仰')]:
        k=neck.shape_key_add(name=label,from_mix=False)
        k.slider_min=-1.
        q=pts.copy()
        q[:,axis]+=dist*.0018*(1 if axis==0 else -1)
        k.data.foreach_set('co',q.ravel())
        d=k.driver_add('value').driver
        d.type='SCRIPTED'
        v=d.variables.new()
        v.name='a'
        v.type='SINGLE_PROP'
        v.targets[0].id=cervical
        v.targets[0].data_path='rotation_euler[%s]'%rot
        d.expression='sin(a)'
    # Set a broader, soft shadow underneath the jaw where it meets the throat.
    attr=neck.data.color_attributes['Pigment']
    rgba=np.empty((len(p),4),'f')
    attr.data.foreach_get('color_srgb',rgba.ravel())
    w=ease((227.-h)/14.)*ease((h-196.)/10.)
    rgba[:,:3]+=w[:,None]*(np.array([166.,120.,127.])/255.-rgba[:,:3])*.29
    attr.data.foreach_set('color_srgb',rgba.ravel())
    for m in face.modifiers:
        if m.name.startswith('Ink |'):m.thickness*=.61
deform_neck()

# Let the left hair tip slide behind the rising shirt collar.
for strand in collar_hair:
    ob=actors[strand]
    p=points(ob)
    q=p.copy()
    q+=ease((p[:,2:3]-698)/97)*np.array([-5.,62.,-3.])
    morph(ob,p,q,'侧倾','衣领避让','max(0,min(1,-v*9.8))')

# Evaluate the actual narrowed, retracted cheek surface at arbitrary x and h.
fp=points(face)
rings=fp.reshape(340,320,3)[:,:81]
def skin(x,h):
    x,h=np.broadcast_arrays(np.abs(x),h)
    t=np.clip((h-154)*(339/609),0,338.9999)
    i=t.astype(int)
    def row(j):
        a=rings[j]
        k=np.clip(np.sum(a[...,0]<=x[...,None],axis=-1)-1,0,79)
        f=(x-rings[j,k,0])/np.maximum(rings[j,k+1,0]-rings[j,k,0],.00001)
        return rings[j,k,1]+f*(rings[j,k+1,1]-rings[j,k,1])
    return row(i)*(1-(t-i))+row(i+1)*(t-i)

def tint():
    # Remove marks under the open eyes that would otherwise show through
    # the closed eyelids. Preserve the surrounding painted complexion.
    x,y,h=fp.T
    r=np.abs(x)
    attr=face.data.color_attributes['Pigment']
    rgba=np.empty((len(fp),4),'f')
    attr.data.foreach_get('color_srgb',rgba.ravel())
    mask=ease((r-14)/26)*ease((194-r)/22)*ease((h-412)/56)*ease((612-h)/32)*ease((-y-34)/55)
    warm=np.exp(-((h-604)/39)**2-((r-108)/70)**2)
    shadow=np.exp(-((h-512)/24)**2-((r-107)/70)**2)
    wash=np.array([242,216,204])+warm[:,None]*[-4,-28,-29]+shadow[:,None]*[-6,-12,-12]
    rgba[:,:3]+=(wash/255-rgba[:,:3])*mask[:,None]
    attr.data.foreach_set('color_srgb',rgba.ravel())
    mat=face.data.materials[0].copy()
    face.data.materials[0]=mat
    mat.name='Wave | cheek warmth'
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    flush=np.exp(-((h-599)/38)**2-((r-111)/67)**2)*ease((-y-53)/55)
    a=face.data.color_attributes.new(name='Blush',type='BYTE_COLOR',domain='POINT')
    a.data.foreach_set('color',np.repeat(flush.astype('f'),4))
    face.data.color_attributes.active_color=face.data.color_attributes['Pigment']
    tint=nodes.new('ShaderNodeVertexColor')
    tint.layer_name='Blush'
    tint.location=(-820,440)
    v=nodes.new('ShaderNodeMath')
    v.operation='MULTIPLY'
    v.location=(-550,440)
    drive(v.inputs[1],'default_value','微笑','0.149*v*v')
    mix=nodes.new('ShaderNodeMixRGB')
    mix.location=(-250,250)
    mix.inputs[2].default_value=(.99,.225,.205,1)
    src=next(n for n in nodes if n.type=='VERTEX_COLOR' and n.layer_name=='Pigment')
    src.location=(-550,100)
    emit=next(n for n in nodes if n.type=='EMISSION')
    link(tint.outputs[0],v.inputs[0])
    link(v.outputs[0],mix.inputs[0])
    link(src.outputs[0],mix.inputs[1])
    link(mix.outputs[0],emit.inputs[0])
tint()

def arc(r,blink=False):
    t=(r-109)/65
    return 560-5.5*t*t if blink else 541.5+17*t*t-1.8*t

def eyelids(ob,p,prop,blink):
    # Sink only the covered samples behind the skin. The parts of the iris
    # still inside the aperture keep their original roundness and glints.
    x,y,h=p.T
    top=np.tile(h[:156],90)
    bottom=np.tile(h[-156:],90)
    y0=skin(x,h)
    meet=arc(np.abs(x),blink)
    for j in range(1,11):
        t=j/10
        a=top+(meet-top)*t+8*t*(1-t)
        b=bottom+(meet-bottom)*t-3*t*(1-t)
        edge=np.minimum(h-a,b-h)
        q=p.copy()
        q[:,1]+=ease((2.1-edge)/4.2)*(y0-y+4.5)
        if j==10:
            q[:,1]=y0+4.5
        morph(ob,p,q,prop,prop+' %02d'%j,'max(0,1-abs(10*v-%d))'%j)

def stroke(ob,n,blink=False):
    if blink and n.startswith(('Mouth','Flush','Nose')): return
    prop='眨眼' if blink else '眯眼'
    lid=lambda r: arc(r,blink)
    p=points(ob)
    if n.startswith('Eye |'):
        eyelids(ob,p,prop,blink)
        return
    if n.startswith(('Nose','Mouth')): return
    # The ink strokes are tubes of 60 rings. Articulate their paths in
    # drawing space and seat each ring back on the curved facial surface.
    rings=p.reshape(60,12,3)
    mid=rings.mean(axis=1)
    off=rings-mid[:,None,:]
    u=np.linspace(0,1,60)
    s=np.sign(mid[:,0].mean())
    x,y,h=mid.T
    r=np.abs(x)
    w=1.
    if n.startswith('Flush'):
        prop='微笑'
        xx=x+s*(2-6*u)
        hh=h-7+3.5*(u-.5)
        depth=1.25
        w=1.18
    elif n.startswith('Brow'):
        amount=9.5 if s>0 else 6.5
        hh=h-amount*(.55+.45*np.sin(np.pi*u))
        high=np.stack((x,skin(x,hh)-2.2,hh),axis=-1)
        if not blink: morph(ob,p,(high[:,None]+off).reshape(-1,3),'抬眉')
        xx=x
        hh=(457-10*np.sin(np.pi*u)+12*u) if blink else 456-22*np.sin(np.pi*u)+9*u
        depth=3.
        w=.94
    elif n.startswith('Lid fold'):
        xx=x
        hh=lid(r)-18+3*(u-.5)-(11 if blink else 4)*np.sin(np.pi*u)
        depth=2.1
        w=.84
    elif n.startswith('Upper lashes'):
        rr=np.interp(u,np.arange(8)/7,[43,59,93,127,150,163,171,178])
        xx=s*rr
        hh=lid(rr)-.8-6*ease((u-.87)/.13)
        depth=9-3*u
        w=1.17 if blink else 1.15
    elif n.startswith('Lower lashes'):
        xx=x
        hh=lid(r)-1.25
        depth=5.
        w=.56
    elif n.startswith('Silk lash'):
        xx=s*(r-4-5*u)
        hh=lid(np.abs(xx))-(9 if blink else 17)*u
        depth=12.
        w=1.04
    elif n.startswith('Wing'):
        xx=s*(148+31*u)
        hh=lid(np.abs(xx))-17*u
        depth=8.
        w=.88
    elif n.startswith('Lash flick'):
        xx=s*(155+26*u)
        hh=lid(np.abs(xx))-9*u
        depth=8.
        w=.82
    elif n.startswith('Lash | curl'):
        xx=x
        hh=lid(r)-1-(11 if blink else 15)*u
        depth=8+8*u
        w=.7
    else: raise RuntimeError(n)
    q=np.stack((xx,skin(xx,hh)-depth,hh),axis=-1)
    shape=(q[:,None,:]+off*np.asarray(w).reshape(-1,1,1)).reshape(-1,3)
    morph(ob,p,shape,prop)

for src in bpy.data.collections['02   Eyes & expression'].objects:
    stroke(actors[src.name],src.name)
    stroke(actors[src.name],src.name,True)

# Curve the smile on the actual face. A ribbon between the lips is uncovered
# as the lower lip drops, with a warm inner shadow and an upper highlight.
def paint(mesh,rgb):
    a=mesh.color_attributes.get('Pigment') or mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
    color=rgb.reshape(-1,3)
    a.data.foreach_set('color_srgb',np.column_stack((np.clip(color/255.,0.,1.),np.ones(len(color)))).astype('f').ravel())
    mesh.color_attributes.active_color=a
    mesh.update()

def surface(name,pos,rgb,dst,mat):
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name))
    dst.objects.link(obj)
    n,m=pos.shape[:2]
    ids=np.arange(n*m).reshape(n,m)[:-1,:-1].ravel()
    faces=np.stack((ids,ids+1,ids+m+1,ids+m),axis=-1)
    obj.data.from_pydata(pos.reshape(-1,3).tolist(),[],faces.tolist())
    obj.data.materials.append(mat)
    paint(obj.data,rgb)
    return obj

def lips():
    oldmouth=actors['Mouth']
    oldmouth.hide_render=True
    oldmouth.hide_viewport=True
    mat=bpy.data.materials['01   Face & neck']
    t=np.sin(np.linspace(-pi/2,pi/2,140))[None,:]
    v=np.linspace(0,1,48)[:,None]
    def shape(smile,part):
        a=np.maximum(0.,1.-t*t)
        xx=t*(21.+24.8*smile+5.7*part)+0.*v
        line=680.3+3.6*ease(np.abs(t)*1.12)-.36*t
        happy=687.4-12.6*t*t-.84*t+.32*np.exp(-(t/.33)**2)
        arc=line*(1.-smile)+happy*smile
        width=(2.15+1.23*smile)*a**.47*(1.-(.37+.60*smile)*np.exp(-(t/.285)**2))
        # The upper teeth meet the lip line. Open the lower jaw along
        # a separate round arc and preserve the corners of the smile.
        upper=676.3-9.4*a**.23-.84*t
        hh=arc+(v-.5)*width+part*(upper-happy+v*64.5*a**.50)
        return np.stack((xx,skin(xx,hh)-1.36,hh),axis=-1)
    p=shape(0,0)
    depth=ease((v-.08-.14*t*t)/.47)
    red=np.array([108.,56.,57.])+depth[...,None]*[79.,40.,32.]
    tongue=ease((v-.32-.33*t*t)/.15)
    red+=(np.array([207.,119.,110.])-red)*tongue[...,None]
    red+=(np.array([144.,73.,68.])-red)*ease((v-.934)/.066)[...,None]
    # Taper the enamel towards both dark corners. Keep a narrow ink edge.
    edge=.025+.026*t*t
    enamel=ease((v-edge)/.027)*ease((.201+.029*t*t-v)/.026)*ease((.775-np.abs(t))/.085)
    tooth=np.array([247.,224.,215.])-ease((np.abs(t)-.45)/.33)[...,None]*[30.,35.,32.]
    red+=(tooth-red)*enamel[...,None]
    red+=(np.array([92.,51.,50.])-red)*ease((.032-v)/.03)[...,None]
    mouth=surface('Act  |  Smile on cheek plane',origin+p*axes,red,oldmouth.users_collection[0],mat)
    attach(mouth,head)
    morph(mouth,p,shape(1,0),'微笑')
    morph(mouth,shape(1,0),shape(1,1),'唇间')
    # An opening mouth crosses the upper lip, the crease and the lower lip.
    # Evaluate the facial surface at both smile and jaw samples. Adjacent
    # samples contribute only the depth residual, preserving the drawn outline.
    neutral,grin,jaw=p,shape(1.,0.),shape(1.,1.)
    for i in range(5):
        for j in range(9):
            if (i,j) in ((0,0),(4,0),(4,8)):continue
            s,o=i/4.,j/8.
            linear=neutral+s*(grin-neutral)+o*(jaw-grin)
            fix=shape(s,o)
            fix[...,0]=linear[...,0]
            fix[...,2]=linear[...,2]
            name='贴面 %d · %d'%(i,j)
            expr='max(0,1-abs(4*v-%d))*max(0,1-abs(8*op-%d))'%(i,j)
            morph(mouth,linear,fix,'微笑',name,expr)
            drivers=mouth.data.shape_keys.animation_data.drivers
            var=drivers[-1].driver.variables.new()
            var.name='op'
            var.type='SINGLE_PROP'
            var.targets[0].id=head
            var.targets[0].data_path='["唇间"]'
    mat=mat.copy()
    mat.name='Wave | lip shading'
    mouth.data.materials[0]=mat
    nodes=mat.node_tree.nodes
    join=mat.node_tree.links.new
    vc=next(n for n in nodes if n.type=='VERTEX_COLOR')
    em=next(n for n in nodes if n.type=='EMISSION')
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.16,.068,.069,1.)
    drive(mix.inputs[0],'default_value','唇间','min(1,3.2*v)')
    join(vc.outputs[0],mix.inputs[2])
    join(mix.outputs[0],em.inputs[0])
lips()

# Arm kinematics, in the full figure drawing (1 unit = 1.8 mm). Z points up.
SCALE=.0018
ZERO=np.array([0.,0.,957.])
def W(q):return (np.asarray(q)+ZERO)*SCALE
def unitv(p):return p/np.linalg.norm(p,axis=-1,keepdims=True)
def bell(t):return np.exp(-t*t)
def interpolate(rows,q):
    table=np.asarray(rows,float)
    t,y=table[:,0],table[:,1:]
    d=np.diff(y,axis=0)/np.diff(t)[:,None]
    m=np.zeros_like(y)
    l,r=d[:-1],d[1:]
    m[1:-1]=np.divide(2*l*r,l+r,out=np.zeros_like(l),where=l*r>0)
    x=np.clip(q,t[0],t[-1])
    i=np.clip(np.searchsorted(t,x)-1,0,len(t)-2)
    step=(t[i+1]-t[i])[...,None]
    v=(x-t[i])[...,None]/step
    return y[i]+ease(v)*(y[i+1]-y[i])+step*v*(1.-v)*((1.-v)*m[i]-v*m[i+1])
def setmesh(ob,p):
    ob.data.vertices.foreach_set('co',np.asarray(p,dtype='f').ravel())
    ob.data.update()

# Shape the palm and fingertips in the same local space as the moving knit.
# Sample the garment beneath each pad, keeping the wrist aligned to the cuff.
from mathutils.bvhtree import BVHTree
def cloth_tree(ob):
    xyz=(points(ob)*axes+origin)/SCALE-ZERO
    return BVHTree.FromPolygons(xyz.tolist(),[poly.vertices[:] for poly in ob.data.polygons])
fabric=[cloth_tree(actors[key]) for key in actors if key.startswith(('Sweater | soft folds','V rib | neckline','Oxford | folded point collar'))]
def fit_palm(f,w,dep,t):
    if f<=34:return
    _,_,_,_,P,_,_,_,T,Wd,D,_=arm_pose(f,False)
    xyz=P+t[:,None]*T+w[:,None]*Wd+dep[:,None]*D
    gap=np.full(len(xyz),np.inf)
    for i,(x,y,z) in enumerate(xyz):
        for tree in fabric:
            hit=tree.ray_cast((-x,-180,z),(0,1,0))[0]
            if hit is not None:gap[i]=min(gap[i],hit.y-y)
    # Fit the weight of the hand to the chest first, then lay down the
    # knuckles in sequence. Leave a small margin for the outlines.
    factor=ease((f-34.)/5.)
    palm=np.clip(np.min(gap[:545])-1.45,-9.,6.)
    shift=palm*ease((t+5.)/13.)
    for i in range(5):
        ids=slice(545+217*i,None if i==4 else 762+217*i)
        u=t[ids]
        g=gap[ids]
        lo,hi=(11.,36.) if i==4 else (26.,[68.,67.,62.,56.][i])
        centers=np.linspace(lo,hi,6)
        values=[palm]
        for c in centers[1:]:
            distance=np.min(g+np.abs(u-c)*.66)-1.52
            alpha=ease((c-lo)/14.)
            values.append(palm+(np.clip(distance,-7.,min(17.,values[-1]+.55*(hi-lo)/5.))-palm)*alpha)
        shift[ids]=np.interp(u,centers,values)
    dep+=factor*shift/D[1]

# Key the broad lean first, then layer the faster shoulder and head impulses.
# f, torso pitch, roll and turn, relative neck nod, tilt and turn, rise
beats=[
 (1, .3,-.8,.4, 0,-.5,0,0),
 (7,-1.,-.6,0,-1.2,2.,.4,1.),
 (12,1.1,.6,-1.2,1.4,4.,.7,.5),
 (17,3.,1.4,-2.5,2.,4.4,1.6,0),
 (22,-3.,1.,-3.,-2.,3.,3.,1.3),
 (29,-8.,-.7,-2.2,-4.,-3.,2.2,2.4),
 (34,-5.,-1.7,-1.4,-1.,-5.,1.,1.6),
 (39,5.1,-3.,-.8,2.4,-5.5,.5,-1.),
 (45,15.4,-4.3,-1.8,1.6,-6.5,1.1,-2.4),
 (51,18.6,-4.8,-2.2,1.,-6.,1.5,-2.7),
 (56,13.4,-3.8,-1.3,-1.4,-4.,1.3,-1.2),
 (62,5.,-.4,.3,-3.,-.4,-.2,1.),
 (68,-6.,2.4,1.8,-4.,3.9,-1.6,1.3),
 (75,-13.,4.,2.5,-4.,7.3,-2.,2.),
 (80,-9.5,3.6,1.9,-2.,6.4,-1.9,1.1),
 (86,1.8,.5,.8,2.5,1.1,-.6,0),
 (91,12.1,-2.5,-2.5,1.2,-5.,1.6,-1.),
 (96,21.,-4.,-2.,1.7,-7.7,1.7,-2.6),
 (101,16.,-4.3,-1.7,-.8,-6.,1.5,-1.6),
 (107,7.,-2.2,-1.4,-2.,-1.,1.6,-.5),
 (113,-5.6,1.9,.7,-3.7,4.9,-.5,1.2),
 (118,-10.,3.5,2.,-3.2,7.,-1.9,1.6),
 (124,-3.,2.,.6,.8,6.,-.2,1.1),
 (131,7.,-.8,-1.,1.5,2.7,.6,-.7),
 (136,9.,-1.7,-2.3,.5,3.4,2.,-1.),
 (141,4.5,-.9,-1.8,-.6,5.2,1.9,.1),
 (145,3.5,-.7,-1.5,-.1,5.6,1.6,.2)]
# Targets are in the moving chest frame. T, width and dorsal axes are
# carried by the wrist, with the chest side mirrored by wrist_matrix.
reaching=[
(1,-111,-57,-481,9,-11,-73,.05),
(11,-110,-62,-480,10,-10,-70,.07),
(18,-113,-97,-453,20,-11,-67,.17),
(23,-113,-148,-403,43,-4,-64,.47),
(28,-110,-183,-329,79,10,-66,.82),
(33,-94,-197,-271,110,20,-58,1.),
(37,-82,-210,-251,116,25,-51,1.),
(42,-78,-217,-246,115,22,-48,1.),
(48,-72,-213,-240,111,20,-48,1.),
(57,-77,-206,-243,108,18,-51,.98),
(66,-86,-196,-250,108,18,-56,.97),
(75,-95,-179,-285,99,21,-61,.93),
(83,-91,-189,-283,99,23,-59,.96),
(90,-80,-209,-257,111,22,-52,1.),
(95,-71,-217,-240,117,19,-49,1.),
(100,-73,-211,-242,114,23,-48,1.),
(110,-87,-197,-269,102,23,-55,.97),
(117,-96,-181,-293,98,22,-61,.96),
(125,-89,-191,-279,102,25,-57,.96),
(134,-84,-202,-258,110,22,-53,1.),
(145,-84,-202,-266,107,24,-55,.98)]
clasp=[
(1,-108,-51,-483,9,-9,-70,0),
(10,-104,-68,-475,12,-6,-77,.08),
(16,-97,-111,-435,33,4,-88,.19),
(22,-91,-148,-371,82,23,-112,.39),
(26,-81,-150,-334,129,35,-134,.58),
(30,-64,-121,-321,161,43,-156,.78),
(34,-45,-87,-315,180,46,-170,.95),
(39,-35,-73,-312,186,49,-178,1.),
(46,-36,-73,-316,186,48,-178,1.),
(59,-34,-73,-315,186,48,-178,1.),
(72,-33,-74,-310,185,46,-178,1.),
(81,-33,-74,-309,185,45,-178,1.),
(94,-36,-73,-315,186,49,-178,1.),
(106,-35,-73,-313,186,48,-178,1.),
(118,-32,-74,-309,185,47,-178,1.),
(134,-33,-74,-314,186,48,-178,1.),
(145,-35,-73,-315,186,49,-178,1.)]
def shake(f):
    # Fresh impulses for each breath. The shorter ripples fall away
    # before she inhales and starts a second fit of laughter.
    return sum(amp*bell((f-t)/span)*sin((f-t)*2*pi/period)
        for t,span,period,amp in [(20,6,7.4,.25),(49,16,7.2,1.),(72,9,8.,.7),
                (97,11,6.6,1.),(116,11,7.6,.84),(134,7,8.,.36)])
def frame3(pitch,lat,roll):
    t=np.array([sin(lat),-cos(lat)*sin(pitch),-cos(lat)*cos(pitch)])
    w=np.array([-cos(lat),-sin(lat)*sin(pitch),-sin(lat)*cos(pitch)])
    d=-np.cross(t,w)
    return t,cos(roll)*w+sin(roll)*d,cos(roll)*d-sin(roll)*w
def arm_pose(f,right=True):
    x,y,z,h,k,r,opened=interpolate(reaching if right else clasp,float(f))
    s=shake(f-.5)
    if right:
        x+=1.6*s
        z+=4.8*s
        h+=2.8*shake(f-1.3)
        k+=1.1*s
    else:
        z+=.74*s
        x+=4.2*opened
        z-=7.4*opened
        y-=7.8*opened
        r+=7.*opened
        h+=9.*opened
        k+=5.4*opened
    lift=opened*((6.3 if right else 2.0)+3.7*shake(f))
    S=np.array([-61.5,3.-.44*lift,-267.+lift])
    P=np.array([x,y,z])
    if right:
        # Keep the pointing hand aimed through each bow. The upper arm
        # counter-rotates in the sagittal plane as the waist rocks.
        pitch=interpolate(beats,float(f))[0]+1.78*shake(f)
        undo=radians(-.85*pitch*opened)
        u,v=(P-S)[1:]
        P[1:]=S[1:]+[u*cos(undo)-v*sin(undo),u*sin(undo)+v*cos(undo)]
        h+=.77*pitch*opened-5.*opened
        k+=1.2*opened
        r+=7.*opened
    
    # Solve the elbow position using the intersection circle of two
    # spheres, with an outward/downward pole. No elbow or wrist stretching.
    L=np.linalg.norm(P-S)
    assert 68<L<232.5,(f,right,L)
    ray=(P-S)/L
    a=(L*L+111.5**2-121.**2)/(2.*L)
    pole=np.array([-.72,.06,-1.]) if right else np.array([-.64,.05,-1.])
    bend=unitv(pole-ray*np.dot(ray,pole))
    E=S+ray*a+bend*math.sqrt(111.5**2-a*a)
    U=unitv(E-S)
    F=unitv(P-E)
    T,Wd,D=frame3(*np.deg2rad([h,k,r]))
    C=unitv(.84*F+.16*T)
    V=unitv(Wd-np.dot(C,Wd)*C)
    N=-np.cross(C,V)
    return S,U,E,F,P,C,V,N,T,Wd,D,opened


def sleeve(f,right):
    S,U,E,F,P,C,V,N,T,Wd,D,opened=arm_pose(f,right)
    # Build the two independent, nearly straight panels from the bones.
    # s is material distance to the elbow. Each longitudinal yarn turns
    # at its own mitre. The outer ones extend past the joint centre, the
    # inner ones finish early in the crook, then turn within a short dart.
    axis=unitv(np.cross(U,F))
    bend=math.acos(np.clip(np.dot(U,F),-1,1))
    n0=np.cross(axis,U)
    s=np.linspace(-133.5,98.,148)[:,None]
    b=np.arange(90)[None,:]*(2*pi/90)
    front=unitv(np.array([0.,-1.,0.])+U*U[1])
    p0=(front@n0)*np.cos(b)+(np.cross(U,front)@n0)*np.sin(b)
    lat=(front@axis)*np.cos(b)+(np.cross(U,front)@axis)*np.sin(b)
    load=ease((bend-.35)/1.38)
    # Preserve the hand knit volume above and below the joint. Narrow
    # slightly towards the ulna and gather into the ribbed wrist.
    widths=[(-133.5,2),(-113,24.),(-97,24.4),(-81,24.3),(-60,23.9),
            (-44,23.25),(-32,22.1),(-21,21.6),(-11,20.1),(0,19.8),
            (12,20.1),(22,21.7),(35,22.6),(50,22.4),(63,21.35),
            (72,21.15),(80,22.6),(87,23.35),(92,22.1),(96,19.5),(98,16.9)]
    r=interpolate(widths,s[:,0])
    cap=24.*np.sqrt(np.maximum(.008,1.-(np.minimum(s+111.5,0.)/22.1)**2))
    r=np.where(s<-111.5,cap,r)
    p,_=drape(s,b,load,right)
    r=r+p
    # The elbow tip has a much smaller turn radius than the sleeve width.
    half=bend*.5
    dart=6.5*bend
    a=np.clip(.5*s/6.5+half,0.,bend)
    direction=n0*np.cos(a)-U*np.sin(a)
    mid=unitv(n0+np.cross(axis,F))
    c=10.2+15.9*p0
    cut=c*math.tan(half)
    upper=np.minimum(s+dart,0.)-(cut-dart)*ease((s+107.)/(107.-dart))
    lower=np.maximum(s-dart,0.)+(cut-dart)*ease((94.-s)/(94.-dart))
    upper+=cut-dart
    lower-=cut-dart
    rail=E+(c[...,None]*mid/cos(half))-c[...,None]*direction[:,None,:]
    rail+=np.minimum(upper,0.)[...,None]*U+np.maximum(lower,0.)[...,None]*F
    normal=direction[:,None,:]*p0[...,None]+axis*lat[...,None]
    # Align the final cross sections and the oval cuff at the hand.
    weight=ease((s-63.)/35.)
    last=unitv(F+(C-F)*weight)
    normal=unitv(normal-last[:,None,:]*np.sum(normal*last[:,None,:],axis=-1,keepdims=True)*weight[...,None])
    rail+=weight[...,None]*23.*(F-C)
    r+=ease((s-87.)/11.)*(.8-1.7*np.sqrt(np.maximum(0.,1.-(normal@V)**2)))
    q=rail+normal*r[...,None]
    # Extra sleeve cap as the shoulder raises.
    q[:,:,2]+=1.8*ease((f-22.)/10.)*bell((s+107.)/17.)
    # Press a short, soft plane into the knit over the olecranon.
    # The plane follows the two bones, never the position of the camera.
    plane=unitv(mid+.145*unitv(F+U))
    over=-(q-E)@plane-21.3
    over=np.maximum(0.,over)+np.maximum(3.25-np.abs(over),0.)**2/13.
    q+=plane*(.86*over*load*bell((s/29.)**2))[...,None]
    q[:,:,2]-=.94*load*bell((s+2.)/29.)
    # Even out interpolation close to the seam without rounding the point.
    mask=(ease((s+52.)/23.)*ease((54.-s)/25.)*(.34+.54*ease((p0+.9)/1.42)))[...,None]
    for _ in range(4):
        q[1:-1]+=.44*mask[1:-1]*(q[2:]+q[:-2]-2.*q[1:-1])

    if not right:q[:,:,0]*=-1.
    return W(q.reshape(-1,3))

def drape(s,b,load,right):
    # The inner seam fans into two diagonal tucks across the upper arm,
    # and a shorter fold on the forearm. The elbow point is under tension.
    a=b-radians(13. if right else -33.)
    t=np.cos(a)
    side=np.sin(a)
    distance=1.-t
    crush=load*ease((t+.94)/1.22)
    pinch=-6.-21.*distance+2.6*side
    second=-18.5-28.*distance-2.9*side
    slit=5.+11.5*distance-2.*side
    third=20.+13.*distance+3.8*side
    gate=ease((s+112.)/22.)*ease((98.-s)/8.)
    wrinkle=(.48*np.sin(5*b+s*.057)+.36*np.cos(3*b-s*.07)+.24*np.sin(7*b+s*.064)
             +1.1*bell((s-83.)/13.)*np.sin(.34*s+1.7*np.sin(3*b)))
    def valley(c,width=3.0):
        # Concave seam in the shade, thicker fold just beside it.
        x=(s-c)/width
        return -bell(x)+.73*bell((x-1.55)/1.38)
    relief=(2.7*valley(pinch,3.35)+2.53*valley(second,3.7)*ease((t+.64)/.86)
            +2.74*valley(slit,3.55)+1.86*valley(third,3.8)*ease((t+.86)/.93))
    loft=1.5*bell((s+13.)/9.)+1.26*bell((s-16.)/10.)
    # Tension ridges on the outside stop short of the joint itself.
    tension=load*ease((.4-t)/1.07)*(1.35*bell((s+24.+6.*side)/4.9)
             -.86*bell((s+18.+6.*side)/3.5)+1.15*bell((s-23.+7.*side)/5.7))
    height=(wrinkle+crush*(loft+relief)+tension)*gate
    shade=crush*(-10.5*bell((s-pinch)/3.7)-8.3*bell((s-second)/4.4)*ease((t+.72)/.74)
               -10.8*bell((s-slit)/3.7)-5.*bell((s-third)/4.7)*ease((t+.78)/.91)
               -7.*bell(s/10.)+4.*bell((s-pinch-5.)/5.)+4.*bell((s-slit-6.)/5.))
    # A long, off-axis diagonal pulls towards the inner seam.
    w=s-(12.+17.*distance+2.*side)
    cut=load*ease((.85-side)/1.35)*ease((t+1.06)/.48)
    highlight=1.74*bell((w-5.)/5.4)
    height+=cut*gate*(highlight-1.1*bell(w/3.))
    shade+=cut*(2.16*highlight-7.8*bell(w/3.5))
    shade+=load*ease((-side+.13)/.79)*(-5.2*bell((s+12.+8.*distance)/3.)+2.6*bell((s+8.+8.*distance)/6.))
    return height,gate*(shade+height*1.2)

def shade_merino(ob,right):
    c=np.empty((len(ob.data.vertices),4),'f')
    ob.data.color_attributes['Pigment'].data.foreach_get('color_srgb',c.ravel())
    c=c[:,:3].reshape(148,90,3)*255.
    s=np.linspace(-133.5,98.,148)[:,None]
    b=np.arange(90)[None,:]*(2*pi/90)
    # Keep the merino colours, soften any hint of a second painted rib.
    base=np.array([39.,49.,71.])
    c+=(base-c)*(.15+.70*ease((s-65.)/19.))[...,None]
    def colour(load):
        _,shade=drape(s,b,load,right)
        shade+=1.25*np.cos(6*b+.052*s)+.48*np.sin(43*b)-3.*ease((s-85.)/10.)
        return c+shade[...,None]*np.array([.93,1.,1.18])
    paint(ob.data,colour(1.))
    relaxed=ob.data.color_attributes.new(name='Relaxed',type='BYTE_COLOR',domain='POINT')
    flat=colour(0.).reshape(-1,3)
    relaxed.data.foreach_set('color_srgb',np.column_stack((np.clip(flat/255.,0.,1.),np.ones(len(flat)))).astype('f').ravel())
    ob.data.color_attributes.active_color=ob.data.color_attributes['Pigment']
    # Blend the painted fold shading in geometry so the vertex-colour
    # viewport and the final render follow the same elbow animation.
    ng=bpy.data.node_groups.new('Wave  |  右肘针织褶影','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link=ng.links.new
    def node(kind,x,y):
        n=ng.nodes.new(kind)
        n.location=(x,y)
        return n
    mesh=node('NodeGroupInput',-540,270)
    output=node('NodeGroupOutput',480,270)
    mix=node('ShaderNodeMixRGB',-110,50)
    for i,attr in enumerate(['Relaxed','Pigment']):
        read=node('GeometryNodeInputNamedAttribute',-470,30-185*i)
        read.data_type='FLOAT_COLOR'
        read.inputs['Name'].default_value=attr
        link(read.outputs['Attribute'],mix.inputs[i+1])
    save=node('GeometryNodeStoreNamedAttribute',180,270)
    save.data_type='BYTE_COLOR'
    save.domain='POINT'
    save.inputs['Name'].default_value='Pigment'
    link(mesh.outputs[0],save.inputs['Geometry'])
    link(mix.outputs[0],save.inputs['Value'])
    link(save.outputs[0],output.inputs[0])
    for f in range(1,146,2):
        _,u,_,v,*rest=arm_pose(f,right)
        bend=math.acos(np.clip(np.dot(u,v),-1,1))
        mix.inputs[0].default_value=float(ease((bend-.35)/1.38))
        mix.inputs[0].keyframe_insert(data_path='default_value',frame=f)
    mod=ob.modifiers.new('肘窝明暗','NODES')
    mod.node_group=ng
    ob.modifiers.move(len(ob.modifiers)-1,0)


def mirror(v,right):return v if right else v*[-1,1,1]
def wrist_matrix(v,d,t,right):
    return Matrix(np.column_stack((mirror(-v if right else v,right),mirror(d,right),mirror(t,right)))).to_quaternion()

def animate_arm(right):
    suffix='' if right else '.001'
    side=-1 if right else 1
    sleeve_ob=actors['Sleeve | gathered'+suffix]
    shade_merino(sleeve_ob,right)
    palm=actors['Hand | palm'+suffix]
    cuff_objects=[actors[n+suffix] for n in ('Cuff | knit rib','Cuff | cotton piping')]
    # Use local frames at the wrist so that the hand and cuffs can rotate rigidly.
    for ob in [palm,*cuff_objects]:
        ob.rotation_mode='QUATERNION'
    raw=(points(palm)*axes+origin)/SCALE-ZERO-[side*177.,3.,-466.]
    local_t=(side*raw[:,0]-raw[:,2])/math.sqrt(2)
    local_d=(side*raw[:,0]+raw[:,2])/math.sqrt(2)
    local_w=raw[:,1]
    def handpose(f):
        amt=interpolate(reaching if right else clasp,float(f))[-1]
        w=local_w.copy()
        t=local_t.copy()
        dep=local_d.copy()
        for i in range(4):
            which=slice(545+217*i,545+217*(i+1))
            t0=[31.9,32.55,31.65,30.08][i]
            d0=[2.1,1.17,-.15,-1.75][i]
            extent=[68.31,67.35,61.65,55.68][i]-t0
            v=np.clip((local_t[which]-t0)/extent,0.,1.)
            if right:
                # Open the index and bring the other pads into the palm.
                grip=ease((f-12.)/12.)
                flex=.17+.835*grip if i else .2+.29*grip-.49*ease((f-21.)/10.)
                if i==0:
                    dep[which]-=(v*.9+ease((v-.55)/.48)*3.05)*amt
                    t[which]+=3.2*v*amt
                    w[which]+=.38*(w[which]+12.8)*ease((v-.53)/.35)*amt
                else:
                    w[which]=(w[which]-[0,-3.72,4.88,12.87][i])*(1.+.095*grip)+[0,-3.72,4.88,12.87][i]+v*[0.,.78,-.35,-2.6][i]*grip
            else:
                flex=.16*(1.-amt)+.04*amt
                w[which]+=v*amt*[-.66,.1,.33,1.46][i]
                dep[which]+=v*(1.+i*.59)*amt
            for pivot,beta in [(.76,57.),(.47,98.),(.016,79.)]:
                tbase=t0+extent*pivot
                dbase=d0+(np.mean(local_d[which][-9:])-d0)*pivot
                a=radians(beta*flex)*ease((v-pivot+.15)/.29)
                u,z=t[which]-tbase,dep[which]-dbase
                t[which]=tbase+np.cos(a)*u+np.sin(a)*z
                dep[which]=dbase+np.cos(a)*z-np.sin(a)*u
        thumb=slice(1413,None)
        ph=ease((local_t[thumb]-12.)/30.)
        if right:
            grip=ease((f-14.)/13.)
            w[thumb]+=ph*grip*21.7
            t[thumb]-=ph*grip*7.
            dep[thumb]-=ph*grip*1.1
        else:
            w[thumb]-=ph*amt*3.
            dep[thumb]+=amt*ease((local_t[thumb]-6.)/24.)*12.
            t[thumb]-=ph*amt*5.5
        if right:
            q=ease((local_t+4.)/34.)*amt
            w*=1.+.145*q
            dep*=1.+.149*q
            t*=1.+.103*q
        else:fit_palm(f,w,dep,t)
        return np.stack((w*side,dep,t),axis=-1)*SCALE
    setmesh(palm,handpose(1))
    palm.shape_key_add(name='Basis',from_mix=False)
    bundle=palm.data.shape_keys
    bundle.use_relative=False
    for f in [1,9,12,15,18,20,22,24,26,28,30,32,34,37,40,46,51,59,68,75,81,87,97,106,117,127,135,145]:
        if f>1:
            key=palm.shape_key_add(name='手势 %03d'%f,from_mix=False)
            key.data.foreach_set('co',handpose(f).astype('f').ravel())
        bundle.key_blocks[-1].interpolation='KEY_CARDINAL'
        bundle.eval_time=bundle.key_blocks[-1].frame
        bundle.keyframe_insert('eval_time',frame=f)
    for fc in bundle.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'

    if right:
        pigment=np.empty((len(raw),4),'f')
        palm.data.color_attributes['Pigment'].data.foreach_get('color_srgb',pigment.ravel())
        rgb=pigment[:,:3]*255.
        warm=ease((local_t+1.)/9.)*ease((7.-local_d)/11.)
        rgb+=warm[:,None]*[6.2,8.2,7.9]
        # A soft occlusion between the foreshortened index and curled fingers.
        edge=np.zeros_like(local_t)
        edge[545:762]=.65*ease((4.8-local_d[545:762])/5.)*ease((local_t[545:762]-32.)/12.)*ease((66.-local_t[545:762])/12.)
        edge[762:1413]=ease((local_t[762:1413]-32.)/14.)*.82
        edge[1413:]=ease((local_t[1413:]-17.)/15.)*.82
        rgb-=edge[:,None]*[15.,24.,22.]
        paint(palm.data,np.minimum(rgb,[248,221,207]))
    for j,ob in enumerate(cuff_objects):
        seg=60 if j else 92
        v=np.linspace(0,1,len(ob.data.vertices)//seg)[:,None]
        a=np.arange(seg)[None,:]*(2*pi/seg)
        if j:
            t=-4.+v*4.3; w=16.8-.4*v;d=15.5-.5*v
        else:
            t=-25.+v*22.1;w=18.6-1.5*v;d=17.6-1.45*v
        p=np.stack((-side*w*np.cos(a),d*np.sin(a),t+0*a),axis=-1)*SCALE
        setmesh(ob,p)
    # A succession of absolute sleeve poses preserves the cut of the elbow
    # without external handlers or a simulation cache.
    frames=list(range(1,146,2))
    first=sleeve(1,right)-sleeve_ob.location[:]
    setmesh(sleeve_ob,first)
    sleeve_ob.shape_key_add(name='Basis',from_mix=False)
    keys=sleeve_ob.data.shape_keys
    keys.use_relative=False
    for i,f in enumerate(frames):
        if i>0:
            key=sleeve_ob.shape_key_add(name='衣袖 %03d'%f,from_mix=False)
            key.data.foreach_set('co',(sleeve(f,right)-sleeve_ob.location[:]).astype('f').ravel())
        keys.key_blocks[-1].interpolation='KEY_CARDINAL'
        keys.eval_time=keys.key_blocks[-1].frame
        keys.keyframe_insert('eval_time',frame=f)
    for fc in keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'
    last={}
    for f in range(1,146):
        S,U,E,F,P,C,V,N,T,Wd,D,opened=arm_pose(f,right)
        loc=W(mirror(P,right))
        for ob in [palm,*cuff_objects]:
            rot=wrist_matrix(Wd,D,T,right) if ob==palm else wrist_matrix(V,N,C,right)
            if ob in last and rot.dot(last[ob])<0:rot.negate()
            last[ob]=rot.copy()
            ob.location=loc
            ob.rotation_quaternion=rot
            ob.keyframe_insert('location',frame=f,group='手腕轨迹')
            ob.keyframe_insert('rotation_quaternion',frame=f,group='掌心朝向')

    print('CHECK arm',side,keys.key_blocks[-1].frame,flush=True)
animate_arm(True)
animate_arm(False)

def rot(ob,values,f):
    ob.rotation_euler=tuple(radians(a) for a in values)
    ob.keyframe_insert('rotation_euler',frame=f,group='动作')
initial=body.location.copy()
for f in range(1,146):
    x,y,z,a,b,c,rise=interpolate(beats,float(f))
    s=shake(f)
    h=shake(f-1.6)
    body.location=initial+Vector((.00085*s,0,.0018*(rise+1.56*s)))
    body.keyframe_insert('location',frame=f,group='重心')
    rot(body,(x+1.78*s,y+.32*s,z+.31*h),f)
    a+=1.65*h
    b+=.94*shake(f-.64)
    rot(cervical,(.42*a,.51*b,0.),f)
    rot(head,(.58*a,.49*b,c-.56*s),f)
    delayed=interpolate(beats,float(f-2))
    drag=delayed[0]+delayed[3]-x-a
    sway=delayed[1]+delayed[4]-y-b
    rot(hair,(.21*drag-.56*h,.32*sway+.47*shake(f-2.1),-.24*h),f)
    rot(crest,(.5*drag+1.12*shake(f-2),.65*sway+1.4*shake(f-2.2),-.6*h),f)
    for side,fin in fins.items():
        rot(fin,(.16*drag,.21*sway+side*.84*shake(f-1.27),.41*h),f)

# Eyelids, parting lips and cheeks have separate rhythms.
laugh=[
 (1,.19,0,0,.1),(7,.26,.01,0,.86),(12,.54,0,.13,.46),
 (18,.78,.02,.34,.28),(22,.83,.12,.69,.21),(25,.94,.52,.88,.34),
 (29,1.,.83,1.,.43),(34,.97,.61,.79,.58),
 (38,.95,.65,.31,.7),(42,.98,.84,.42,.52),
 (45,1.,.96,.91,.35),(48,1.,.84,1.,.32),(53,1.,.75,1.,.4),
 (59,1.,.64,.9,.33),(62,.96,.34,.48,.43),(66,.92,.08,.27,.57),
 (69,.97,.44,.62,.48),(73,1.,.92,1.,.23),(78,1.,1.,1.,.28),
 (82,1.,.67,.97,.37),(85,.94,.27,.71,.49),(88,.91,.18,.23,.66),
 (92,.98,.78,.44,.5),(95,1.,.97,1.,.31),(101,1.,.9,1.,.23),
 (106,1.,.74,.96,.31),(111,.95,.26,.53,.33),
 (114,.98,.62,.74,.41),(118,1.,.92,1.,.27),(122,1.,.85,1.,.28),
 (127,.96,.42,.65,.35),(132,.95,.54,.33,.68),
 (136,.94,.4,.36,.53),(141,.91,.08,.25,.32),(145,.87,.015,.2,.23)]
for f in range(1,146):
    smile,op,squint,brow=interpolate(laugh,float(f))
    op=np.clip(op+.175*op*shake(f-1.35),0.,1.)
    for k,v in [('微笑',smile),('唇间',op),('眯眼',squint),('抬眉',brow)]:
        head[k]=float(v)
        head.keyframe_insert(data_path='["'+k+'"]',frame=f,group='笑意')
for ob in [body,cervical,head,hair,crest,*fins.values()]:
    ob.animation_data.action.name=ob.name

# Small tears well at the outer corners and roll across the cheek surface.
def waterdrop(s,number,path):
    mat=bpy.data.materials['01   Face & neck']
    angle=np.linspace(0,2*pi,43)[None,:]
    rad=np.linspace(.001,1.,19)[:,None]
    u=rad*np.cos(angle)
    w=rad*np.sin(angle)
    shade=ease((rad-.76)/.22)
    diffuse=np.array([202.,234.,245.])+w[...,None]*np.array([29.,16.,8.])
    diffuse+=(np.array([100.,153.,180.])-diffuse)*shade[...,None]*.78
    shine=ease((.39-np.hypot(u+.25*s,w+.3))/.18)+ease((.22-np.hypot(u-.37*s,w-.39))/.12)
    diffuse+=(np.array([255.,255.,255.])-diffuse)*shine[...,None]
    def drop(f):
        x,h,rx,rh,point=interpolate(path,float(f))
        x=s*(x+rx*u*(1+point*w*.37))
        h=h+rh*w
        depth=skin(x,h)-(12.+9.*(1-rad**2)) if number==0 else skin(x,h)-(2.+5.*(1-rad**2))
        return world(x,depth,h)
    ob=surface('Act  |  笑泪 %d %d'%(s,number),drop(path[0][0]),diffuse,face.users_collection[0],mat)
    attach(ob,head)
    ob.shape_key_add(name='Basis',from_mix=False)
    keys=ob.data.shape_keys
    keys.use_relative=False
    for i,row in enumerate(path):
        f=row[0]
        if i:
            key=ob.shape_key_add(name='泪光 %03d'%f,from_mix=False)
            key.data.foreach_set('co',drop(f).astype('f').ravel())
        keys.key_blocks[-1].interpolation='KEY_LINEAR'
        keys.eval_time=keys.key_blocks[-1].frame
        keys.keyframe_insert('eval_time',frame=f)
for s in (-1,1):
    waterdrop(s,0,[(1,161,553,.001,.001,0),(35,161,553,.001,.001,0),
        (45,162,556,8.4,5.1,0),(51,164,556,12.8,6.4,0),(60,163,558,11.3,6.,0),
        (66,160,568,8.7,5.,0),(74,163,556,12.,6.8,0),(81,164,557,10.,6.,0),
        (88,159,569,9.,5.,0),(95,163,556,13.,7.,0),(105,163,556,12.,6.4,0),
        (111,162,563,10.,5.,0),(119,164,557,9.5,5.,0),(126,163,558,9.,4.7,0),
        (131,162,567,7.,4.,0),(139,159,570,4.,2.7,0),(145,159,570,2.7,1.8,0)])
waterdrop(-1,1,[(1,164,558,.001,.001,0),(50,164,558,.001,.001,0),
    (60,162,565,6.8,8.,.8),(68,158,577,7.8,10.2,.9),(79,151,594,8.4,11.2,.92),
    (87,146,603,8.4,10.,.64),(98,144,610,7.8,9.6,.73),(108,141,620,6.,8.,1),
    (113,137,628,3.8,6.,.8),(119,131,634,.001,.001,0)])
waterdrop(1,1,[(1,163,558,.001,.001,0),(83,163,558,.001,.001,0),
    (94,163,563,7.,8.,.7),(100,162,574,8.,10.,.9),(105,161,588,8.,10.,1.),
    (114,156,600,7.9,10.4,.95),(124,154,608,7.,9.6,.9),(136,151,614,5.6,6.8,.67),
    (144,150,616,4.,5.4,.61)])
for f,title in [(1,'愣住'),(12,'忍笑'),(22,'吸气'),(32,'指向镜头'),(39,'捂胸'),
    (49,'笑弯腰'),(65,'偷看'),(76,'仰头大笑'),(89,'再指一下'),(97,'笑出泪'),
    (118,'后仰'),(133,'缓气'),(144,'余笑')]:
    sc.timeline_markers.new(title,frame=f)
cam=old.camera.copy()
cam.data=cam.data.copy()
controls.objects.link(cam)
cam.name='Lens  |  Laugh'
sc.camera=cam
cam.data.type='PERSP'
cam.data.sensor_fit='HORIZONTAL'
cam.data.sensor_width=36.
cam.data.lens=36.*1040./685.
cam.rotation_euler=(pi/2,0,0)
cam.data.passepartout_alpha=1.
cam.location=W((0,-1040,-206.))

def daylight():
    x,z=np.meshgrid(np.linspace(-720,720,251),np.linspace(-210,650,175))
    g=np.exp(-.65*((x/252.)**2+((z-219.)/233.)**2))
    rgb=np.array([186.,184.,184.])+g[...,None]*[45.,39.,31.]
    back=surface('Light  |  Pearl grey',W(np.stack((x,x*0+420,-z),axis=-1)),rgb,controls,bpy.data.materials['01   Face & neck'])
    back.hide_select=True
    back.visible_shadow=False
daylight()

sc.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.camera=cam
        sp.region_3d.view_perspective='CAMERA'
        aspect=max(1.,area.width/max(1,area.height))
        sp.region_3d.view_camera_zoom=50*(2*math.sqrt(.88*min(1.,(16/9)/aspect))-math.sqrt(2))
        sp.region_3d.view_camera_offset=(0.,0.)
        sp.region_3d.view_location=W((0,0,-205))
        sp.region_3d.view_distance=1.4
        sp.overlay.show_overlays=False
        sp.shading.type='SOLID'
        sp.shading.light='FLAT'
        sp.shading.color_type='VERTEX'
        sp.shading.background_type='VIEWPORT'
        sp.shading.background_color=(.61,.76,.75)
    elif area.type=='PROPERTIES':
        area.spaces.active.context='OBJECT'
for ob in bpy.context.selected_objects:ob.select_set(False)
head.select_set(True)
bpy.context.view_layer.objects.active=head
bpy.context.view_layer.update()
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.compression=20
if args and args[0]!='save':
    folder=Path(args[0])
    sc.render.resolution_percentage=50
    sc.cycles.samples=6
    pref=bpy.context.preferences.addons["cycles"].preferences
    pref.compute_device_type="OPTIX"
    pref.get_devices()
    for d in pref.devices:d.use=(d.type=="OPTIX")
    sc.cycles.device="GPU"
    for f in args[1:]:
        sc.frame_set(int(f))
        sc.render.filepath=str(folder/(f+'.png'))
        bpy.ops.render.render(write_still=True,scene=sc.name)
else:
    if target.exists():raise FileExistsError(target)
    sc.frame_set(46)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
