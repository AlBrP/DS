"""Flash or Pro — a 7.5 second DS-chan acting clip (180 frames at 24 fps).

Build from the FlashPro folder:
    blender -b ../FaceSizeBridge/DS_Girl_FaceSizeBridge.blend --python src/animate.py
Then render the saved scene (reloading lets all shape-key drivers settle):
    blender -b DS_Girl_FlashPro.blend -o //frames/FlashPro_ -a

Beats (frame = sample + 1):
  f1-55   natural, overlapping lift; curled hand lands centered under the chin
          (arrival around f45; fingers/wrist settle through f55) while the left
          arm folds across the chest underneath as a brace
  f29-79  tilts toward screen-right and thinks; “Flash” pops in at f47
  f77-113 pouts, shakes her head “no” (n=88-114); “Flash” fades out f101-112
  f115-127 post-shake beat: head holds upright and she blinks before turning
  f129-143 turns to screen-left; “Pro” pops in at f131; brief thinking hold
  f151-180 brightens, closes her smiling eyes, and nods in approval (to f180)

Both arms are solved with true 3D two-bone IK (WRIST_KEYS depth) so the right
hand really presses against the underside of the chin and the left arm crosses
the chest beneath it.  The right hand is turned to follow the forearm (pitch
180 / positive lateral) so the wrist bend is relaxed instead of ~75 degrees.
The camera does a slow push-in with a small lateral drift; the text is
a screen-fixed sticker overlay compensated against the camera zoom.  Flash / Pro
use deep bright blue #0F3CFF with a warm-white keyline.  Only the original pair
of eyebrows is used (no overlay copies, no eyeball object animation).  Arm/hand,
mouth ribbon and hair/fin rigs come from WanWaveV3; Sea glass is built for this
orthographic 16:9 camera.  See FlashPro.md for notes.
"""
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
target = base / "DS_Girl_FlashPro.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Flash or Pro')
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
sc.frame_start, sc.frame_end = 1, 180
sc.render.filepath = '//frames/FlashPro_'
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
for name in ('眯眼','眨眼','微笑','抬眉','唇间','皱眉','撇嘴'):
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
    # Asymmetric tight pout used for the rejecting beat.
    a=np.maximum(0.,1.-t*t)
    xx=16.5*t+3.0+0.*v
    hh=681.2+6.0*np.abs(t)**1.6+2.2*t+(v-.5)*(2.4*a**.47*(1.-.42*np.exp(-(t/.30)**2)))
    pout=np.stack((xx,skin(xx,hh)-1.36,hh),axis=-1)
    morph(mouth,p,pout,'撇嘴','撇嘴')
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
    return mouth
mouth_ribbon=lips()

# A frown shape for the original pair of brows (no overlay copies).
def brow_frown(ob):
    p=points(ob)
    rings=p.reshape(60,12,3)
    mid=rings.mean(axis=1)
    off=rings-mid[:,None,:]
    u=np.linspace(0,1,60)
    s=np.sign(mid[:,0].mean())
    x,y,h=mid.T
    depth0=y-skin(x,h)
    th=np.interp(u,[0,.15,.31,.51,.69,.85,1.0],[478,466,454,447,444,445,448])
    th=th+(1.0*(1-u)**1.5 if s>0 else 0.)
    xx=x-s*4.0*(1-u)**1.5
    q=np.stack((xx,skin(xx,th)+depth0,th),axis=-1)
    weight=1.0+.32*(1-u)**1.2
    shape=(q[:,None,:]+off*weight[:,None,None]).reshape(-1,3)
    morph(ob,p,shape,'皱眉','皱眉')
for n in ('Brow','Brow.001'):
    brow_frown(actors[n])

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
    # The Flash/Pro action keeps the torso upright; only the arm and head move.
    return 0.0, 0.0

def local_point(n,x,y):
    angle,dz=torso(n)
    pivot=.925/SCALE-957.
    u=(x-cx)/px
    z=(cy-y)/px-pivot-dz
    return np.array([u*cos(angle)-z*sin(angle),0.,pivot+u*sin(angle)+z*cos(angle)])
def angle_axis(v):
    return math.atan2(-v[1],-v[2]),math.asin(v[0])

# Total head pose (degrees): nod, side tilt, turn. 0-based samples.
HEAD_KEYS=[
 (0,0,0,0),(6,.2,0,0),(10,.4,0,0),(18,-.4,1.6,.8),
 (28,-1.4,4.2,2.4),(38,-2.1,6.8,4.),(44,-2.2,7.2,4.2),(48,-2.,6.8,4.),(58,-1.9,6.6,3.8),
 (68,-2.,6.5,3.9),(78,-1.5,5.8,2.4),(84,-.8,5.,1.2),(88,-.4,4.4,.4),
 (92,.2,3.6,10.5),(98,.2,3.2,-10.5),(104,.2,2.8,8.5),(110,0.,2.4,-7.),
 (114,-.2,2.1,0.),(119,-.3,1.7,.15),(124,-.4,1.4,.1),
 (128,-.8,-.2,-.5),(133,-1.5,-4.,-2.7),(138,-1.95,-6.6,-3.9),(143,-2.,-7.,-4.),
 (150,-1.4,-6.6,-3.6),(154,-.2,-5.6,-2.4),
 (158,4.2,-4.2,-1.),(163,-2.2,-3.4,-.6),(168,4.,-2.8,-.4),(173,-1.8,-2.2,-.2),
 (177,2.6,-1.8,0.),(179,.8,-1.7,.1)]
def head_state(n):
    return interpolate(HEAD_KEYS,float(n))

# Wrist x,y in camera pixels, hand pitch, lateral angle and pronation,
# extension of fingers and their spread.
HAND_KEYS=[
 (0,398,960,5,-11,-75,0,0),(4,398,960,5,-11,-75,0,0),
 (8,400,952,7,-11,-74,0,0),(12,408,925,16,-11,-71,.008,0),
 (17,430,865,38,-12,-64,.02,.005),(23,474,770,72,-14,-63,.05,.015),
 (29,525,660,112,-15,-80,.085,.03),(35,575,565,145,-6,-92,.12,.055),
 (40,616,517,166,6,-98,.09,.065),(44,639,479,176,14,-102,.055,.07),
 (47,643,470,181,18,-104,.03,.075),(50,643,473,179,18,-103,.015,.07),
 (54,643,472,180,18,-104,.01,.07),(179,643,472,180,18,-104,.01,.07)]
# Upper arm/elbow image-plane hints; the 3D IK picks the elbow branch from these.
ELBOW_KEYS=[
 (0,439,721,0),(4,439,721,0),(8,438,714,.4),(12,434,696,.9),
 (17,428,666,1.5),(23,422,634,1.9),(29,420,608,2),(35,426,606,2),
 (40,434,622,2),(44,440,634,2),(48,442,638,2),(52,441,640,2),(179,441,640,2)]
# Desired wrist depth (design-space Y) for the true 3D arm solve. The hand arcs
# forward on the lift, then comes back to rest against the underside of the chin.
WRIST_KEYS=[(0,-64.3),(4,-64.3),(8,-68.),(12,-80.),(17,-100.),(23,-124.),(29,-142.),
            (35,-146.),(39,-124.),(42,-94.),(45,-70.),(48,-58.),(51,-52.5),(54,-50.8),(179,-50.8)]
# Left arm: rest -> folded across the chest. Pixel targets are actual screen coords;
# the IK routine works in mirrored local coords and converts via 2*cx-x.
LEFT_WRIST_KEYS=[(0,843.5,987.5,-18.),(6,843.5,987.5,-18.),
 (12,834.,952.,-28.),(18,800.,875.,-42.),(24,752.,790.,-58.),
 (30,704.,730.,-72.),(36,662.,688.,-82.),(40,630.,662.,-88.),
 (44,600.,646.,-91.),(48,585.,640.,-92.),(179,585.,640.,-92.)]
LEFT_ELBOW_KEYS=[(0,830.,726.,0.),(6,830.,726.,0.),(12,828.,716.,.3),(18,824.,704.,.9),
 (24,822.,694.,1.4),(30,822.,686.,1.8),(36,824.,682.,2.0),(42,826.,682.,2.0),
 (48,826.,683.,2.0),(179,826.,683.,2.0)]
LEFT_HAND_KEYS=[(0,5.,-6.,-71.),(6,5.,-6.,-71.),(12,8.,-2.,-70.),
 (18,18.,10.,-69.),(24,30.,28.,-68.),(30,42.,45.,-67.),(36,50.,57.,-67.),
 (42,54.,63.,-67.),(48,55.,65.,-67.),(179,55.,65.,-67.)]
def hand_state(n):
    x,y,pitch,latitude,roll,opened,spread=interpolate(HAND_KEYS,float(n))
    nod,roll_h,yaw=head_state(n)
    w=ease((n-24.)/14.)
    # The chin sits just below the head pivot: it mostly follows yaw and nod.
    x+=w*(-.5*roll_h+1.38*yaw)
    y+=w*(1.38*nod)
    # Contact assist: the straightened/rotated fist rides slightly up as the head
    # nods down, keeping the knuckles pressed into the underside of the chin.
    y-=w*float(np.interp(nod,[-1.9,.2,.8,2.9],[0.,3.65,8.5,10.9]))
    return np.array([x,y,pitch,latitude,roll,opened,spread])

def frame3(pitch,lat,roll):
    t=np.array([sin(lat),-cos(lat)*sin(pitch),-cos(lat)*cos(pitch)])
    w=np.array([-cos(lat),-sin(lat)*sin(pitch),-sin(lat)*cos(pitch)])
    d=-np.cross(t,w)
    return t,cos(roll)*w+sin(roll)*d,cos(roll)*d-sin(roll)*w

L1,L2=111.5,121.
def depth_state(n):
    return interpolate(WRIST_KEYS,float(n))[0]
def solve_elbow(S,P,hint):
    # Exact two-bone IK for a wrist target that has a real depth.  The elbow
    # is picked from the solution circle by matching the image-space hint.
    v=P-S; d=np.linalg.norm(v); reach=L1+L2-.75
    if d>reach:
        P=S+v*(reach/d); v=P-S; d=reach
    vh=v/d; a=(L1*L1-L2*L2+d*d)/(2*d)
    r=math.sqrt(max(0.,L1*L1-a*a)); C=S+a*vh
    ref=np.array([0.,1.,0.]) if abs(vh[1])<.9 else np.array([1.,0.,0.])
    e1=np.cross(vh,ref); e1/=np.linalg.norm(e1); e2=np.cross(vh,e1)
    th=np.linspace(0.,2.*pi,361,endpoint=False)
    Es=C[None]+r*(np.cos(th)[:,None]*e1[None]+np.sin(th)[:,None]*e2[None])
    ix=Es[:,0]*px+cx; iy=cy-Es[:,2]*px
    j=int(np.argmin((ix-hint[0])**2+(iy-hint[1])**2))
    return P,Es[j]

def arm_pose(f,right=True):
    n=float(f-1)
    if right:
        x,y,pitch,latitude,roll,opened,spread=hand_state(n)
        # Wrist and cuff settle a few frames after the hand reaches the chin.
        y-=3.4*ease((n-38.)/12.)
        latitude+=2.35*ease((n-38.)/14.)
        x+=2.6*ease((n-36.)/14.)
        ex,ey,lift=interpolate(ELBOW_KEYS,n)
        raised=ease((n-2.)/28.)
        S=np.array([-61.5,3.-.45*lift,-267.+lift+raised*2.35])
        P=local_point(n,x,y)
        P[1]=float(depth_state(n))
        P,E=solve_elbow(S,P,np.array([ex,ey]))
        U=(E-S)/L1
        F=(P-E)/L2
        lean,_=torso(n)
        T,Wd,D=frame3(radians(pitch),radians(latitude)-lean,radians(roll))
    else:
        xl,yl,Yl=interpolate(LEFT_WRIST_KEYS,n)
        exl,eyl,lift=interpolate(LEFT_ELBOW_KEYS,n)
        h,k,r=interpolate(LEFT_HAND_KEYS,n)
        S=np.array([-61.5,3.-.55*lift,-267.+lift])
        P=local_point(n,2.*cx-xl,yl)
        P[1]=float(Yl)
        P,E=solve_elbow(S,P,np.array([2.*cx-exl,eyl]))
        U=(E-S)/L1
        F=(P-E)/L2
        T,Wd,D=frame3(radians(h),radians(k),radians(r))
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
    q[:,:,2]+=1.8*ease((f-6.)/28.)*bell((s+107.)/17.)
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
    for f in range(1,181,2):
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
            *_,open_amt,spread=hand_state(n)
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
                progress=hand_state(n+.56*(1.5-i))[-2]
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
        for f in range(1, 181):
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
    frames=list(range(1,181,2))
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
    for f in range(1,181):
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

# ---------------------------------------------------------------------------
# Performance. Samples are 0-based; scene frames are n+1 (1..180 = 7.5 s).
# ---------------------------------------------------------------------------
bodykeys=[(1,0,0,0),(180,0,0,0)]
neckkeys=[]
headkeys=[]
for n in range(180):
    nod,roll,yaw=head_state(n)
    neckkeys.append((n+1,.42*nod,.51*roll,.40*yaw))
    headkeys.append((n+1,.58*nod,.49*roll,.60*yaw))
pose(body,bodykeys)
pose(cervical,neckkeys)
pose(head,headkeys)

def trail(ctrl,stiffness,damping,gain,side=1.0):
    phi=np.zeros(3); vel=np.zeros(3); prev=head_state(0)
    for n in range(1,180):
        cur=head_state(n)
        v=cur-prev; prev=cur
        g=np.array([gain[0],gain[1]*side,gain[2]*side])
        vel+=-g*v-stiffness*phi-damping*vel
        phi+=vel
        ctrl.rotation_euler=tuple(radians(float(a)) for a in phi)
        ctrl.keyframe_insert('rotation_euler',frame=n+1,group='跟随')
    ctrl.animation_data.action.name=ctrl.name
trail(hair,.22,.30,(.35,.55,.45))
trail(crest,.22,.16,(.6,.85,.65))
for sign,fin in fins.items():
    trail(fin,.30,.28,(.12,.28,.25),side=sign)

def expression(name,keys):
    for n,v in keys:
        head[name]=float(v)
        head.keyframe_insert(data_path='["'+name+'"]',frame=n+1,group='神情')
expression('眨眼',[(0,0),(8,0),(9,.08),(10,.65),(11,1.),(12,.92),(13,.55),(14,.18),(16,0),
    (62,0),(63,.06),(64,.55),(65,.95),(66,1.),(67,.86),(68,.45),(70,0),
    (119,0),(120,.08),(121,.58),(122,.95),(123,.86),(124,.45),(126,0),(179,0)])
expression('眯眼',[(0,0),(8,0),(16,.04),(28,.08),(40,.10),(52,.10),(62,.07),(72,.10),
    (80,.12),(88,.16),(100,.14),(112,.12),(122,.08),(130,.06),(138,.08),(148,.12),
    (152,.22),(156,.42),(160,.64),(164,.82),(168,.92),(174,.96),(179,.95)])
expression('微笑',[(0,0),(140,0),(146,.02),(150,.14),(154,.32),(158,.52),(162,.74),(166,.92),(170,1.),(179,.99)])
expression('唇间',[(0,0),(154,0),(158,.05),(162,.12),(166,.17),(170,.2),(176,.16),(179,.15)])
expression('抬眉',[(0,.02),(8,.06),(16,.12),(28,.22),(38,.24),(50,.18),(64,.22),(76,.28),
    (84,.14),(92,.04),(104,.02),(116,.03),(126,.14),(138,.22),(146,.34),(152,.56),
    (158,.42),(164,.32),(172,.26),(179,.22)])
expression('皱眉',[(0,0),(20,0),(30,.08),(44,.12),(60,.14),(72,.18),(78,.38),(82,.68),
    (86,.92),(92,.98),(106,.92),(112,.62),(116,.24),(122,.10),(132,.06),(142,.04),
    (150,.02),(154,0),(179,0)])
expression('撇嘴',[(0,0),(18,0),(22,.04),(30,.07),(48,.08),(70,.10),(76,.35),(80,.68),
    (84,.92),(88,1.),(104,1.),(110,.88),(116,.55),(122,.22),(128,.06),(136,.03),
    (144,0),(179,0)])

for ctrl in [head,cervical,body,crest,hair,*fins.values()]:
    for fc in ctrl.animation_data.action.fcurves:
        for p in fc.keyframe_points:
            p.interpolation='BEZIER'
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
        fc.update()
for n,title in [(0,'看屏幕'),(6,'抬手'),(44,'手到下巴'),(46,'Flash 浮现'),(48,'左臂抱胸'),(76,'撇嘴'),(88,'摇头'),
                (114,'停一停'),(128,'换边'),(130,'Pro 浮现'),(143,'继续思考'),(150,'想到'),
                (154,'眯眼笑'),(160,'点头认同'),(174,'收势'),(179,'认可')]:
    sc.timeline_markers.new(title,frame=n+1)
cam=old.camera.copy()
cam.data=cam.data.copy()
cam.name='Lens  |  Flash or Pro'
controls.objects.link(cam)
sc.camera=cam
cam.data.type='ORTHO'
cam.rotation_euler=(pi/2,0,0)
cam.data.passepartout_alpha=1.
S0=1301./px*SCALE
cam_base_loc=W(((640.-cx)/px,-2010.,-208.25))
# frame offset factor x / camera pan dx / lift dz, in design units
CAM_KEYS=[(0,1.080,2.,2.),(30,1.060,0.,1.2),(46,1.045,4.,.8),(84,1.030,9.,.8),
          (92,1.035,7.,.8),(112,1.040,-2.,1.),(128,1.028,-6.,.8),(146,1.018,-7.,1.),
          (160,1.006,-3.,1.4),(172,1.,0.,1.8),(179,1.004,0.,1.8)]
def cam_at(n):
    return interpolate(CAM_KEYS,float(n))
def place_camera(n):
    factor,dx,dz=cam_at(n)
    cam.data.ortho_scale=S0*factor
    cam.location=cam_base_loc+Vector((dx*SCALE,0.,dz*SCALE))
place_camera(0)
def sea_glass():
    # GentleWave's Sea glass wall mapped to this orthographic 16:9 frame.
    half_w=cam.data.ortho_scale/SCALE/2.
    half_h=half_w*sc.render.resolution_y/sc.render.resolution_x
    xc=cam.location.x/SCALE
    hc=957.-cam.location.z/SCALE
    zoom=668./(2.*half_w)
    margin_x,margin_h=35.,30.
    nx=int(round((2.*half_w+2.*margin_x)*zoom/2.8))
    nh=int(round((2.*half_h+2.*margin_h)*zoom/2.8))
    xs=np.linspace(xc-half_w-margin_x,xc+half_w+margin_x,nx)
    hs=np.linspace(hc-half_h-margin_h,hc+half_h+margin_h,nh)
    X,H=np.meshgrid(xs,hs)
    gx=(X-xc)*zoom-4.
    gh=(H-hc)*zoom+205.
    base=np.clip(.3-.43*gx/270.+.3*gh/414.,0.,1.)
    rgb=np.array([249.,242.,224.])+base[...,None]*[-64.,-24.,-12.]
    def glow(c):
        nonlocal rgb
        rgb+=(np.array([255.,252.,239.])-rgb)*c[...,None]
    glow(.36*bell((gx+12)/210)*bell((gh-176)/208))
    glow(.24*bell((gx-.48*gh+260)/29)+.13*bell((gx-.48*gh+214)/10))
    glow(.30*bell((gx-.51*gh-82)/53))
    for cx0,ch0,r,intensity in [(-211,87,30,.31),(-162,50,12,.26),(-248,167,19,.15),
            (-201,293,38,.22),(-137,338,13,.25),(-113,313,9,.2),(168,115,22,.44),
            (216,189,38,.29),(147,160,10,.37),(104,30,16,.22),(148,315,40,.35),(79,344,11,.28)]:
        glow(intensity*ease((r*1.52-np.hypot(gx-cx0,gh-ch0))/(r*.92)))
    rgb=np.clip(rgb,0.,255.)
    back=surface('Light  |  Sea glass',W(np.stack((X,X*0+420.,-H),axis=-1)),rgb,controls,bpy.data.materials['01   Face & neck'])
    back.hide_select=True
    back.visible_shadow=False
sea_glass()

# ----------------------------- Flash / Pro ------------------------------
FONT_PATH=next((p for p in ('/mnt/c/Windows/Fonts/STHUPO.TTF','C:/Windows/Fonts/STHUPO.TTF') if Path(p).exists()),None)
assert FONT_PATH
font=bpy.data.fonts.load(FONT_PATH)
try: font.pack()
except Exception as error: print('font pack skipped',error)
use_glass_state=cam.data.ortho_scale
cam.data.ortho_scale=S0
ORTHO_PX=S0/sc.render.resolution_x
def lin(v):
    v/=255.
    return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def text_material(name,srgb):
    mat=bpy.data.materials.new(name); mat.use_nodes=True
    nt=mat.node_tree; nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial'); out.location=(260,0)
    emit=nt.nodes.new('ShaderNodeEmission'); emit.location=(-200,90)
    emit.inputs['Color'].default_value=(lin(srgb[0]),lin(srgb[1]),lin(srgb[2]),1.)
    emit.inputs['Strength'].default_value=1.
    trans=nt.nodes.new('ShaderNodeBsdfTransparent'); trans.location=(-200,-90)
    mix=nt.nodes.new('ShaderNodeMixShader'); mix.location=(20,0)
    val=nt.nodes.new('ShaderNodeValue'); val.location=(-450,0); val.name='不透明度'; val.outputs[0].default_value=1.
    nt.links.new(val.outputs[0],mix.inputs[0]); nt.links.new(trans.outputs[0],mix.inputs[1])
    nt.links.new(emit.outputs[0],mix.inputs[2]); nt.links.new(mix.outputs[0],out.inputs['Surface'])
    mat.blend_method='BLEND'
    if hasattr(mat,'shadow_method'): mat.shadow_method='NONE'
    return mat,val.outputs[0]
text_col=collection('文字  |  Flash & Pro')
canvas=bpy.data.objects.new('文字 | 画布 · 镜头前',None)
text_col.objects.link(canvas); canvas.parent=cam; canvas.matrix_parent_inverse=Matrix.Identity(4); canvas.empty_display_size=.02
def make_layer(name,body,mat,parent,scale,center,zoff):
    cu=bpy.data.curves.new(name+' · 字','FONT'); cu.body=body; cu.font=font; cu.size=1.; cu.align_x='CENTER'; cu.align_y='CENTER'
    cu.materials.append(mat)
    ob=bpy.data.objects.new(name,cu); text_col.objects.link(ob); ob.parent=parent; ob.matrix_parent_inverse=Matrix.Identity(4)
    ob.scale=(scale,scale,scale); ob.location=(-center[0]*scale,-center[1]*scale,zoff)
    ob.visible_shadow=False; ob.visible_diffuse=False; ob.visible_glossy=False; ob.visible_transmission=False; ob.visible_volume_scatter=False
    return ob
def make_word(name,body,cx_px,cy_px,height_px,rot_deg):
    blue,blue_op=text_material('文字 | '+name+' | 深亮蓝',(15,60,255))
    white,white_op=text_material('文字 | '+name+' | 暖白描边',(251,247,239))
    ctrl=bpy.data.objects.new('文字 | '+name,None); text_col.objects.link(ctrl); ctrl.parent=canvas; ctrl.matrix_parent_inverse=Matrix.Identity(4)
    ctrl.empty_display_type='PLAIN_AXES'; ctrl.empty_display_size=.016; ctrl.rotation_mode='XYZ'
    probe=bpy.data.curves.new('量测','FONT'); probe.body=body; probe.font=font; probe.size=1.; probe.align_x='CENTER'; probe.align_y='CENTER'
    pob=bpy.data.objects.new('量测',probe); text_col.objects.link(pob); bpy.context.view_layer.update()
    dims=pob.dimensions.copy(); corners=[Vector(c) for c in pob.bound_box]
    center=Vector(((min(c.x for c in corners)+max(c.x for c in corners))/2.,(min(c.y for c in corners)+max(c.y for c in corners))/2.,0.))
    base=height_px*ORTHO_PX/dims.y
    bpy.data.objects.remove(pob,do_unlink=True); bpy.data.curves.remove(probe)
    fill=make_layer('文字 | '+name+' · 蓝字',body,blue,ctrl,base,center,.0002)
    edge=make_layer('文字 | '+name+' · 白边',body,white,ctrl,base*1.075,center,-.0004)
    return ctrl,(blue_op,white_op),cx_px,cy_px,rot_deg
flash=make_word('Flash','Flash',1490,255,150,-4.)
pro=make_word('Pro','Pro',420,330,165,4.)
def pop_curve(t,span=8.):
    if t<=0: return 0.
    x=t/span
    return 1.-np.exp(-5.*x)*np.cos(9.2*x)
def flash_pose(n):
    if n<46: return 0.,0.,0.,0.,-4.
    t=n-46
    s=pop_curve(t,span=9.); op=float(ease(t/2.))
    ry=12.*(1.-ease(t/8.)); bob=2.6*math.sin(2.*pi*(n-46)/36.)
    rot=-4.+1.8*math.sin(2.*pi*(n-46)/30.+.4)
    if n>=82: rot+=2.4*math.sin(2.*pi*(n-86)/12.)*float(ease((n-82)/6.))
    fx=fy=0.
    if n>100:
        q=min(1.,(n-100)/11.)
        s*=1.-float(ease(q)); op*=1.-float(ease(min(1.,q*1.25)))
        fx=16.*float(ease(q)); fy=12.*float(ease(q)); rot+=10.*float(ease(q))
    return s,op,fx,ry+bob+fy,rot
def pro_pose(n):
    if n<130: return 0.,0.,0.,0.,4.
    t=n-130
    s=pop_curve(t,span=9.); op=1.
    ry=14.*(1.-ease(t/8.)); bob=2.4*math.sin(2.*pi*(n-130)/38.)
    nod=max(0.,float(head_state(n)[0]))
    ramp=float(ease((n-148)/8.))
    s*=1.+.018*nod*ramp
    yoff=ry+bob+2.0*nod*ramp
    rot=4.+1.6*math.sin(2.*pi*(n-130)/32.+.8)
    return s,op,0.,yoff,rot
def animate_word(word,pose_fn):
    ctrl,mats,cx,cy,base_rot=word
    for n in range(180):
        s,op,fx,fy,rot=pose_fn(n)
        # Sticker overlay: compensate the camera push so words stay put on screen.
        kz=cam_at(n)[0]
        ctrl.location=((cx+fx-960.)*ORTHO_PX*kz,(540.-(cy+fy))*ORTHO_PX*kz,-1.0)
        ctrl.rotation_euler=(0.,0.,radians(rot)); ctrl.scale=(s*kz,s*kz,s*kz)
        ctrl.keyframe_insert('location',frame=n+1,group='文字'); ctrl.keyframe_insert('rotation_euler',frame=n+1,group='文字'); ctrl.keyframe_insert('scale',frame=n+1,group='文字')
        for op_socket in mats:
            op_socket.default_value=op; op_socket.keyframe_insert('default_value',frame=n+1)
    ctrl.animation_data.action.name='文字 | '+ctrl.name.split('| ')[-1]
animate_word(flash,flash_pose)
animate_word(pro,pro_pose)
for act in bpy.data.actions:
    if act.name.startswith('文字'):
        for fc in act.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'
            fc.update()

def animate_camera():
    for n,factor,dx,dz in CAM_KEYS:
        place_camera(n)
        cam.keyframe_insert('location',frame=n+1,group='运镜')
        cam.data.keyframe_insert('ortho_scale',frame=n+1,group='运镜')
    for act,label in [(cam.animation_data.action,'镜头'),(cam.data.animation_data.action,'焦距')]:
        if not act: continue
        act.name='运镜 | '+label
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation='BEZIER'; kp.handle_left_type=kp.handle_right_type='AUTO_CLAMPED'
            fc.update()
    place_camera(0)
animate_camera()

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
if target.exists():raise FileExistsError(target)
sc.frame_set(168)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
