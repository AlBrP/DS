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
target = base / "DS_Girl_WanWaveV3.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Wan Wave III')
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
sc.frame_start, sc.frame_end = 1, 121
sc.render.filepath = '//frames/Wan_'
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

body = control('01  |  呼吸', (0,0,.925))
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
    drive(v.inputs[1],'default_value','微笑','0.081*v*v')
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
        xx=t*(21.+18.6*smile+2.7*part)+0.*v
        line=680.3+3.6*ease(np.abs(t)*1.12)-.36*t
        happy=683.25-8.45*t*t-.84*t+.32*np.exp(-(t/.33)**2)
        arc=line*(1.-smile)+happy*smile
        width=(2.15+1.23*smile)*a**.47*(1.-(.37+.60*smile)*np.exp(-(t/.285)**2))
        # The upper teeth meet the lip line. Open the lower jaw along
        # a separate round arc and preserve the corners of the smile.
        upper=676.3-7.3*a**.23-.84*t
        hh=arc+(v-.5)*width+part*(upper-happy+v*43.3*a**.46)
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

# All reference samples below are zero based. Scene time begins at frame one.
px=2.19
cx=637.
cy=360.-208.25*px
def torso(n):
    sway,h=interpolate([(0,0,0),(7,-1,-.6),(12,.3,0),(20,5,0),(25,6,1.7),
        (32,10,1),(37,10,1),(45,20,-2),(50,12,-1),(56,11,-1),(66,14,-2),
        (72,10,1),(77,6,3),(82,15,1),(89,14,0),(97,12,1),(106,14,1),(120,11,1)],float(n))
    sway-=4.7*bell((n-48.)/11.)+6.5*ease((n-70.)/13.)
    return math.atan(sway/(px*(957.-.925/SCALE-248))),h/px

def local_point(n,x,y):
    angle,dz=torso(n)
    pivot=.925/SCALE-957.
    u=(x-cx)/px
    z=(cy-y)/px-pivot-dz
    return np.array([u*cos(angle)-z*sin(angle),0.,pivot+u*sin(angle)+z*cos(angle)])
def angle_axis(v):
    return math.atan2(-v[1],-v[2]),math.asin(v[0])

# Wrist x,y in camera pixels, hand pitch, lateral angle and pronation,
# extension of fingers and their spread. Follow the wrist independently
# of the fingertips: the hand trails at each reversal.
hand_path=[
 (0,398,960,5,-11,-75,0,0),(12,401,956,5,-10,-75,0,0),
 (16,414,922,17,-9,-68,0,0),(18,423,856,35,-10,-59,0,0),
 (20,427,759,69,-11,-45,0,0),(21,423,708,88,-10,-37,0,0),
 (22,418,674,106,-9,-29,0,0),(23,411,649,121,-8,-20,0,0),
 (24,402,617,139,-7,-12,.015,0),(25,396,575,151,-6,-6,.11,0),
 (26,390,538,158,-5,-3,.36,.02),(27,385,506,164,-5,-2,.61,.04),
 (28,381,482,168,-6,-2,.79,.10),(29,380,466,170,-7,-3,.92,.17),
 (31,386,452,173,-8,-5,1,.31),(33,400,450,173,-9,-6,1,.47),
 (36,410,452,174,-10,-4,1,.75),(39,413,452,173,-11,-2,1,.9),
 (42,430,460,173,-13,-2,1,.99),(45,443,472,172,-13,0,1,1),
 (48,435,474,172,-15,1,1,1),(52,435,467,173,-14,-1,1,.98),
 (55,433,466,174,-13,-1,.99,.97),(61,438,467,173,-13,0,.995,1),
 (65,438,468,173,-12,0,1,1),(67,431,468,174,-12.5,-2,1,1),
 (69,414,465,173,-14,-5,1,1),(72,390,452,171,-22,-9,1,1),
 (74,415,447,174,-17,-5,1,1),(77,449,453,177,1,4,.99,.98),
 (79,425,447,175,-6,-1,1,1),(82,388,443,172,-23,-8,1,1),
 (84,420,444,175,-16,-3,1,1),(87,453,452,177,3.5,4,.99,.99),
 (89,423,445,176,-7,0,1,1),(92,389,442,172,-23,-8,1,1),
 (94,422,446,174,-16,-3,1,1),(96.5,451,453,177,2.7,4,1,1),
 (99,422,447,176,-8,0,1,1),(101.5,389,445,172,-23,-8,1,1),
 (104,416,449,174,-16,-3,1,1),(107,451,456,177,2,4,1,1),
 (109,432,453,176,-5,0,1,1),(112.5,390,451,172,-22,-8,1,.98),
 (115,421,453,175,-14,-3,1,.97),(117.6,442,457,176,.2,3,.99,.95),
 (120,418,454,175,-9,-1,.99,.95)]
# Upper arm/elbow projections follow a smaller, slower arc behind the wrist.
elbows=[
 (0,439,721,0),(12,439,721,0),(16,441,719,0),(19,441,714,1),
 (21,439,707,2),(24,435,698,3),(27,431,679,5),
 (30,429,666,5),(34,437,663,5),(38,440,665,5),
 (45,455,671,6),(49,452,670,5),(55,450,667,4),(62,451,669,4),
 (67,449,669,4),(72,437,665,5),(77,440,660,8),(82,430,655,10),
 (87,438,654,10),(92,429,653,10),(97,439,656,9),(102,430,655,9),
 (107,439,658,9),(112,430,659,8.5),(117,438,661,8),(120,434,660,8)]

def frame3(pitch,lat,roll):
    t=np.array([sin(lat),-cos(lat)*sin(pitch),-cos(lat)*cos(pitch)])
    w=np.array([-cos(lat),-sin(lat)*sin(pitch),-sin(lat)*cos(pitch)])
    d=-np.cross(t,w)
    return t,cos(roll)*w+sin(roll)*d,cos(roll)*d-sin(roll)*w

def arm_pose(f,right=True):
    n=float(f-1)
    if right:
        x,y,pitch,latitude,roll,opened,spread=interpolate(hand_path,n)
        # The end of the white shirt cuff sits just below the wrist joint.
        y-=3.4*ease((n-23.)/6.)
        latitude+=2.35*ease((n-30.)/9.)
        x+=2.6*ease((n-29.)/11.)
        ex,ey,lift=interpolate(elbows,n)
        raised=ease((n-19.)/12.)
        ey-=raised*(7.+4.*bell((n-48.)/16.))
        ex+=raised*(2.2+7.8*bell((n-51.)/16.))
        S=np.array([-61.5,3.-.45*lift,-267.+lift+raised*2.35])
        E=local_point(n,ex,ey)
        # The reference only supplies an image-plane projection. Solve
        # the two depth coordinates from fixed upper and lower arm lengths.
        def forward(start,target,length,margin):
            v=target-start
            v[1]=0.
            v*=min(1.,math.sqrt(length**2-margin**2)/np.linalg.norm(v))
            v[1]=-math.sqrt(max(0.,length**2-np.dot(v,v)))
            return v/length
        U=forward(S,E,111.5,11.)
        E=S+111.5*U
        F=forward(E,local_point(n,x,y),121.,28.)
        lean,_=torso(n)
        T,Wd,D=frame3(radians(pitch),radians(latitude)-lean,radians(roll))
    else:
        a,b,p,l,h,k,r,lift=interpolate([(0,14,9,8,-3,5,-6,-71,0),(17,14.5,8,7,-3,4,-5,-70,0),
            (35,12,10,6,0,4,-2,-68,-.7),(45,8,13,5,2,4,1,-66,-1.1),
            (60,7,13,6,3,5,2,-65,-1.1),(73,9,12,5,3,4,2,-67,-.4),
            (83,7.4,14,3,5,4,2,-68,-2),(110,8,13,4,3,4,2,-67,-1.8),
            (120,8,12,4,3,4,2,-67,-1.6)],n)
        a-=3.*ease((n-31.)/16.)
        a,b,p,l,h,k,r=np.deg2rad([a,b,p,l,h,k,r])
        S=np.array([-61.5,3.-.55*lift,-267.+lift])
        U=np.array([-sin(a)*cos(b),-sin(a)*sin(b),-cos(a)])
        E=S+111.5*U
        F,_,_=frame3(p,l,r)
        T,Wd,D=frame3(h,k,r)
        opened=0.
    P=E+121.*F
    C=unitv(.86*F+.14*T)
    V=unitv(Wd-np.dot(C,Wd)*C)
    N=-np.cross(C,V)
    return S,U,E,F,P,C,V,N,T,Wd,D,opened


def sleeve(f,right):
    if not right:
        return relaxed_sleeve(f,right)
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
    p,_=drape(s,b,load)
    r=r+p
    # The elbow tip has a much smaller turn radius than the sleeve width.
    half=bend*.5
    dart=6.5*bend
    a=np.clip(.5*s/6.5+half,0.,bend)
    direction=n0*np.cos(a)-U*np.sin(a)
    mid=unitv(n0+np.cross(axis,F))
    c=8.6+17.5*p0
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

    return W(q.reshape(-1,3))

def drape(s,b,load):
    # The inner seam fans into two diagonal tucks across the upper arm,
    # and a shorter fold on the forearm. The elbow point is under tension.
    a=b-radians(20.)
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

def shade_merino(ob):
    c=np.empty((len(ob.data.vertices),4),'f')
    ob.data.color_attributes['Pigment'].data.foreach_get('color_srgb',c.ravel())
    c=c[:,:3].reshape(148,90,3)*255.
    s=np.linspace(-133.5,98.,148)[:,None]
    b=np.arange(90)[None,:]*(2*pi/90)
    # Keep the merino colours, soften any hint of a second painted rib.
    base=np.array([39.,49.,71.])
    c+=(base-c)*(.15+.70*ease((s-65.)/19.))[...,None]
    def colour(load):
        _,shade=drape(s,b,load)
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
    for f in range(1,122,2):
        _,u,_,v,*rest=arm_pose(f)
        bend=math.acos(np.clip(np.dot(u,v),-1,1))
        mix.inputs[0].default_value=float(ease((bend-.35)/1.38))
        mix.inputs[0].keyframe_insert(data_path='default_value',frame=f)
    mod=ob.modifiers.new('肘窝明暗','NODES')
    mod.node_group=ng
    ob.modifiers.move(len(ob.modifiers)-1,0)


def relaxed_sleeve(f,right):
    S,U,E,F,P,C,V,N,T,Wd,D,opened=arm_pose(f,right)
    # Sweep rings on both sides of a circular elbow fillet. As the elbow folds,
    # the inner side compresses while the outer surface gains length.
    axis=unitv(np.cross(U,F))
    bend=math.acos(np.clip(np.dot(U,F),-1,1))
    fillet=25.
    cut=fillet*math.tan(.5*bend)
    u=np.linspace(0,1,148)[:,None]
    b=np.arange(90)[None,:]*(2*pi/90)
    origin=E-cut*U
    turn=np.cross(axis,U)
    end=E+cut*F
    span=111.5+98.-2*cut+fillet*bend
    length=-22.+(span+22.)*u
    part=length-(111.5-cut)
    theta=np.clip(part/fillet,0.,bend)
    core=origin+np.minimum(part,0.)*U+fillet*(np.sin(theta)*U+(1-np.cos(theta))*turn)
    core+=np.maximum(part-fillet*bend,0.)*F
    core+=ease((u-.84)/.16)*23.*(F-C)
    # Carry a material meridian along the curve without a sudden twist.
    front=unitv(np.array([0.,-1.,0.])+U*U[1])
    k0=np.cross(U,front)
    def transport(v):
        return v*np.cos(theta)+np.cross(axis,v)*np.sin(theta)+axis*np.dot(axis,v)*(1.-np.cos(theta))
    q=transport(front);k=transport(k0)
    tangent=U*np.cos(theta)+turn*np.sin(theta)
    tangent=unitv(tangent+(C-F)*ease((u-.84)/.16))
    q=unitv(q-tangent*(q*tangent).sum(1)[:,None])
    k=np.cross(tangent,q)
    normal=q[:,None,:]*np.cos(b[...,None])+k[:,None,:]*np.sin(b[...,None])
    # Tailor the cap to the moving shoulder and keep the sweater's gathered hem.
    cap=24.1*np.sqrt(np.maximum(.008,1.-(np.minimum(length,0.)/22.1)**2))
    profile=interpolate([(0,23.9),(.15,24.1),(.3,23.3),(.41,22.4),(.51,20.7),
                         (.56,21.2),(.65,23.),(.77,23.4),(.83,22.),(.88,21.5),
                         (.935,23.1),(.96,22.6),(.99,19.2),(1,16.75)],u[:,0])
    radius=np.where(length<0,cap,profile)
    near_elbow=bell((u-.53)/.066)
    near_wrist=bell((u-.925)/.056)
    ripple=(.63*np.cos(5*b-14*u)+.31*np.sin(3*b+31*u)+
            1.14*near_wrist*np.sin(84*u+1.52*np.sin(3*b))+
            .93*near_elbow*np.sin(80*u+2.6*np.sin(b-1)))
    radius=radius+(ripple*ease((u-.025)/.16)*ease((1-u)/.03))
    # Blend the last few rows toward the slightly oval rib knit.
    radial=np.sqrt(1.-np.minimum(1.,(normal@V)**2))
    radius+=ease((u-.953)/.047)*(.9-1.9*radial)
    p=core[:,None,:]+radius[:,:,None]*normal
    if not right:p[:,:,0]*=-1
    return W(p.reshape(-1,3))

def mirror(v,right):return v if right else v*[-1,1,1]
def wrist_matrix(v,d,t,right):
    return Matrix(np.column_stack((mirror(-v if right else v,right),mirror(d,right),mirror(t,right)))).to_quaternion()

def animate_arm(right):
    suffix='' if right else '.001'
    side=-1 if right else 1
    sleeve_ob=actors['Sleeve | gathered'+suffix]
    if right:shade_merino(sleeve_ob)
    palm=actors['Hand | palm'+suffix]
    cuff_objects=[actors[n+suffix] for n in ('Cuff | knit rib','Cuff | cotton piping')]
    # Use local frames at the wrist so that the hand and cuffs can rotate rigidly.
    for ob in [palm,*cuff_objects]:
        ob.rotation_mode='QUATERNION'
    raw=(points(palm)*axes+origin)/SCALE-ZERO-[side*177.,3.,-466.]
    local_t=(side*raw[:,0]-raw[:,2])/math.sqrt(2)
    local_d=(side*raw[:,0]+raw[:,2])/math.sqrt(2)
    local_w=raw[:,1]
    def handmesh(opened):
        # Resting fingers curve into the palm. The outer digits arrive a little later.
        f=ease((local_t-27.)/36.)
        pinky=ease((local_w+14.)/30.)
        thumb=(1.-ease((local_d+13.)/7.))*ease((-local_w-12.)/6.)
        w=local_w*(1+f*(.069*opened-.032))
        d=local_d-f*(1.-thumb)*((1.-opened)*(8.+5.*pinky)+opened*(.75+2.25*pinky))
        d+=thumb*(1.-opened)*2.7
        t=local_t-f*(1.-opened)*(2.+pinky*2.)
        return np.stack((w*side,d,t),axis=-1)*SCALE
    if not right:
        setmesh(palm,handmesh(0))
    else:
        # Articulate each joint from the fingertip back to the knuckle.
        # Keep the existing continuous mesh and shared webs at the palm.
        # See FaceSizeHands for the ring layout.
        assert len(raw)==545+4*217+265, len(raw)
        def handpose(f):
            n=float(f-1)
            *_,open_amt,spread=interpolate(hand_path,n)
            reach=ease((n-10.)/18.)
            fold=ease((n-11.)/11.)
            w=local_w.copy()
            t=local_t.copy()
            dep=local_d.copy()
            for i in range(4):
                which=slice(545+217*i,545+217*(i+1))
                t0=[31.9,32.55,31.65,30.08][i]
                d0=[2.1,1.17,-.15,-1.75][i]
                extent=[68.31,67.35,61.65,55.68][i]-t0
                # The index opens just ahead of the little finger.
                progress=interpolate(hand_path,n+.56*(1.5-i))[-2]
                flex=(.115+.86*fold)*(1.-progress)
                T0=t[which].copy()
                v=np.clip((T0-t0)/extent,0.,1.)
                w[which]+=v*([-5.4,-.9,2.85,6.4][i]*spread-.76*flex*(i-1.5))
                t[which]+=v*[-2.,1.4,1.,.24][i]*reach
                dep[which]-=v*(1.4+.78*i)*progress
                for pivot,beta in [(.763,40.),(.467,75.),(.016,39.)]:
                    tbase=t0+extent*pivot
                    dbase=d0+(np.average(local_d[which][-9:])-d0)*pivot
                    a=radians(beta*flex)*ease((v-pivot+.15)/.29)
                    u,z=t[which]-tbase,dep[which]-dbase
                    t[which]=tbase+np.cos(a)*u+np.sin(a)*z
                    dep[which]=dbase+np.cos(a)*z-np.sin(a)*u
            thumb=slice(1413,None)
            ph=ease((local_t[thumb]-13.)/30.)
            t[thumb]+=ph*(-6.45*open_amt-9.*fold*(1.-open_amt))
            w[thumb]+=ph*(-11.2*spread+8.0*fold*(1.-open_amt))
            dep[thumb]+=ph*(8.*open_amt-2.*fold*(1.-open_amt))
            # Apparent perspective as the hand comes forward, anchored at
            # the wrist. The elbow and the forearm keep their metric lengths.
            q=ease((local_t+3.)/36.)*reach
            w*=1.+.176*q+.075*reach*bell((local_t-18.)/10.)
            t*=1.+.222*q
            dep*=1.+.073*q
            return np.stack((w*side,dep,t),axis=-1)*SCALE
        setmesh(palm,handpose(1))
        palm.shape_key_add(name='Basis',from_mix=False)
        bundle=palm.data.shape_keys
        bundle.use_relative=False
        for f in [1,8,11,13,15,17,19,21,22,23,24,25,26,27,28,29,30,31,32,34,36,38,41,44,51,57,65,74,78,84,88,93,98,105,109,115,119,121]:
            if f>1:
                key=palm.shape_key_add(name='松指 %03d'%f,from_mix=False)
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
    frames=list(range(1,122,2)) if right else [1,17,31,39,64,83,103,117,121]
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
    for f in range(1,122):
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

def pose(ctrl,keys):
    loc=ctrl.location.copy()
    for f,rx,ry,rz,*offset in keys:
        ctrl.rotation_euler=tuple(radians(a) for a in (rx,ry,rz))
        if offset: ctrl.location=loc+Vector(np.asarray(offset)*unit)
        ctrl.keyframe_insert('rotation_euler',frame=f,group='旋转')
        if offset:ctrl.keyframe_insert('location',frame=f,group='位置')
    ctrl.animation_data.action.name=ctrl.name

# The head roll and centre of the chin were timed separately. Small
# variations in pitch let the eyes stay directed towards the viewer.
look=[
 (0,0,637,374,0,0),(6,-.2,635,371,-.76,-.3),(12,0,637,371,-.6,-.2),
 (17,.3,640,375,.3,.26),(21,-.4,643,378,1.25,.47),(24,-1.1,643,376,.69,.3),
 (29,-1.9,644,370,-.8,0),(33,-1.4,645,370,-1.1,-.2),(36,-1,645,372,-.4,-.25),
 (39,-4.5,646,373,-.2,-.1),(41,-9.2,646,374,.12,-.21),
 (44,-16.2,648,380,.8,-.51),(46,-17.3,645,381,1.25,-.5),
 (49,-15.5,641,380,1.,-.56),(54,-13.9,641,379,.9,-.41),
 (60,-13.3,642,380,1.17,-.27),(65,-12.4,644,380,.88,-.24),
 (68,-9.3,645,378,.48,-.18),(72,-1.3,644,372,-.82,-.1),
 (74,3.4,643,371,-1.,0),(77,10.6,646,374,-.27,.26),
 (80,15.6,652,379,.9,.45),(83,17.,654,382,1.24,.52),(86,15.1,650,380,1.1,.35),
 (90,14.1,653,380,.88,.42),(93,14.5,654,378,.36,.44),
 (97,13.5,653,375,-.48,.36),(102,13.1,655,376,-.38,.31),
 (108,12.25,654,377,-.1,.3),(114,12.3,652,378,.27,.22),(120,11.6,651,377,.1,.25)]
bodykeys=[]
neckkeys=[]
headkeys=[]
for n,roll,_,_,nod,yaw in look:
    lean,dz=torso(n)
    bodykeys.append((n+1,0,math.degrees(lean),0,0,0,dz/.233))
    angle=roll-math.degrees(lean)
    neckkeys.append((n+1,.42*nod,.51*angle,0))
    headkeys.append((n+1,.58*nod,.49*angle,yaw))
pose(body,bodykeys)
pose(cervical,neckkeys)
pose(head,headkeys)
def lag(ctrl,keys):
    pose(ctrl,[(f+1,a,b,c) for f,a,b,c in keys])
lag(hair,[(0,0,0,0),(14,.05,.12,.01),(22,-.1,.28,.07),(31,.16,-.23,-.04),(37,0,0,0),
    (42,-.31,2.6,.1),(46,-.49,1.8,.26),(51,.29,-1.2,-.16),(57,-.1,.25,0),
    (66,.1,-.4,.05),(73,.24,-3.7,-.25),(78,-.1,-3.4,.16),
    (83,-.35,-.85,.04),(88,.31,1.51,-.05),(94,-.12,-.5,.03),(102,.16,.26,0),(120,0,0,0)])
lag(crest,[(0,0,0,0),(17,-.45,.1,0),(23,.86,.5,.04),(32,-.54,-.5,0),
    (38,.28,0,0),(42,-.35,4.,.34),(46,-.42,2.,-.38),(51,.58,-2.13,.1),
    (58,0,.73,.05),(63,0,-.12,0),(72,.48,-4.2,-.27),(80,-.58,-4.55,.34),
    (86,.42,2.5,0),(93,-.1,-1.,0),(99,.45,.52,.03),(108,-.27,-.24,0),(120,.08,.22,0)])
for sign,fin in fins.items():
    lag(fin,[(0,0,0,0),(22,0,.57*sign,0),(30,.05,-.7*sign,.12),(37,.06,.22*sign,.04),
        (43,-.17,1.23,.17),(49,.13,-.6,-.04),(57,.1,0,0),(75,-.18,-1.6,.25),
        (84,.11,.52,-.13),(91,-.12,-.26,-.03),(100,0,.07,.1),(120,0,0,0)])
def expression(name,keys):
    for n,v in keys:
        head[name]=float(v)
        head.keyframe_insert(data_path='["'+name+'"]',frame=n+1,group='神情')
expression('眨眼',[(0,0),(19,0),(20,.13),(21,.78),(22,1.),(23,.91),(24,.60),(25,.30),(27,.04),(29,0),(120,0)])
expression('眯眼',[(0,0),(29,0),(37,.065),(42,.18),(46,.36),(50,.31),(58,.28),
    (65,.29),(73,.23),(78,.28),(84,.29),(91,.27),(98,.25),(105,.24),(120,.215)])
expression('微笑',[(0,.01),(10,.035),(17,.11),(21,.24),(24,.37),(29,.57),(34,.73),
    (40,.82),(45,.98),(51,.97),(61,.95),(67,.94),(71,.81),(76,.82),(79,.96),
    (81,.83),(84,1.),(91,1.),(95,.87),(101,.82),(120,.8)])
expression('唇间',[(0,0),(41,0),(42,.33),(43,.61),(45,.77),(48,.82),(54,.73),
    (60,.7),(65,.68),(68,.58),(69,.42),(70,.16),(71,0),(76,0),
    (77,.14),(78,.77),(79,.9),(80,.6),(81,0),(82,0),(83,.71),
    (85,1.),(88,.99),(91,.9),(93,.5),(94,.13),(95,0),(120,0)])
expression('抬眉',[(0,.01),(16,.16),(22,.1),(28,.28),(35,.24),(42,.36),(48,.31),
    (65,.32),(73,.28),(80,.43),(86,.35),(94,.26),(120,.21)])

for ctrl in [head,cervical,body,crest,hair,*fins.values()]:
    for fc in ctrl.animation_data.action.fcurves:
        for p in fc.keyframe_points:
            p.interpolation='BEZIER'
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
        fc.update()
for n,title in [(0,'相视'),(15,'提肘'),(22,'眨眼'),(24,'蜷指'),(31,'掌心向前'),(40,'偏头'),(47,'笑'),
                (67,'转向'),(72,'挥手'),(78,'拜'),(83,'拜 '),(95,'抿唇笑'),(117,'挥手 · 停留')]:
    sc.timeline_markers.new(title,frame=n+1)
cam=old.camera.copy()
cam.data=cam.data.copy()
cam.name='Lens  |  Wan wave'
controls.objects.link(cam)
sc.camera=cam
cam.data.type='ORTHO'
cam.rotation_euler=(pi/2,0,0)
cam.data.passepartout_alpha=1.
cam.location=W(((640.-cx)/px,-2010.,-208.25))
cam.data.ortho_scale=1301./px*SCALE
def daylight():
    x,z=np.meshgrid(np.linspace(-325,325,171),np.linspace(0,430,115))
    g=np.exp(-.65*((x/252.)**2+((z-219.)/233.)**2))
    rgb=np.array([188.,187.,184.])+g[...,None]*[37.,36.,35.]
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
    sc.render.resolution_percentage=120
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
    audio=base/'src'/'Reference.wav'
    track=sc.sequence_editor_create().sequences.new_sound('HappyWan  |  原声',str(audio),1,1)
    track.sound.pack()
    track.sound.filepath='//src/Reference.wav'
    sc.render.use_sequencer=True
    sc.frame_set(87)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
