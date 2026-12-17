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
target = base / "DS_Girl_GentleWaveV2.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Gentle Wave II')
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
sc.render.resolution_x, sc.render.resolution_y = 1440, 1080
sc.render.resolution_percentage = 100
sc.render.image_settings.color_mode = 'RGB'
sc.render.fps = 24
sc.sync_mode = 'FRAME_DROP'
sc.frame_start, sc.frame_end = 1, 132
sc.render.filepath = '//frames/WaveII_'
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
head = control('02  |  歪头 · 目光 · 微笑',world(0,0,708),body)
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
# Anchor the lower neck to the shirt and blend the upper rings into the tilt.
neck=actors['Neck']
weights=ease((807-points(neck)[:,2])/146)
vg=neck.vertex_groups.new(name='颈部过渡')
for i in range(72):
    vg.add(list(range(i*96,(i+1)*96)),float(weights[i*96]),'REPLACE')
hook=neck.modifiers.new('颈部随动','HOOK')
hook.object=head
hook.vertex_group=vg.name
hook.matrix_inverse=head.matrix_world.inverted() @ neck.matrix_world
neck.modifiers.move(len(neck.modifiers)-1,0)

# Let the left hair tip slide behind the rising shirt collar.
for strand in collar_hair:
    ob=actors[strand]
    p=points(ob)
    q=p.copy()
    q+=ease((p[:,2:3]-698)/97)*np.array([-5.,62.,-3.])
    morph(ob,p,q,'侧倾','衣领避让','max(0,min(1,-v*5.2))')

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
    t=np.linspace(-1,1,90)[None,:]
    v=np.linspace(0,1,28)[:,None]
    # The shape is parameterized by horizontal position and upper-to-lower depth.
    def shape(smile,part):
        xx=t*(22.2+15.5*smile+2.*part)+0.*v
        a=1-t*t
        line=680.3+3.6*ease(np.abs(t)*1.12)-.36*t
        happy=685.35-11.85*t*t-.84*t+.6*np.exp(-(t/.33)**2)
        arc=line*(1-smile)+happy*smile
        width=(1.5+1.6*smile)*a**.48*(1-.33*np.exp(-(t/.2)**2))
        hh=arc+(v-.5)*width+part*a**.91*(-9.5+v*24.2)
        return np.stack((xx,skin(xx,hh)-1.18,hh),axis=-1)
    p=shape(0,0)
    red=np.array([104.,63.,68.])+v[...,None]*np.array([90.,32.,38.])+0.*t[...,None]
    tongue=ease((v-.48-.20*t*t)/.13)*ease((.94-v)/.17)
    red+=tongue[...,None]*[40.,42.,39.]
    glint=ease((v-.13)/.045)*ease((.3-.135*t*t-v)/.06)*ease((.88-np.abs(t))/.24)
    red+=(np.array([255.,231.,217.])-red)*glint[...,None]
    red+=(np.array([98.,56.,60.])-red)*(ease((v-.82)/.16)+ease((.12-v)/.08))[...,None]
    mouth=surface('Act  |  Smile on cheek plane',origin+p*axes,red,oldmouth.users_collection[0],mat)
    attach(mouth,head)
    morph(mouth,p,shape(1,0),'微笑')
    morph(mouth,shape(1,0),shape(1,1),'唇间')
    # Correct depth through the roll of the lips in intermediate poses.
    for a,b in [(.5,0.),(1.,.5)]:
        partial=shape(a,b)
        curr=p+a*(shape(1,0)-p)+b*(shape(1,1)-shape(1,0))
        morph(mouth,curr,partial,'微笑' if b==0 else '唇间','弧面 '+str(a),'4*v*(1-v)')
    mat=mat.copy()
    mat.name='Wave | lip shading'
    mouth.data.materials[0]=mat
    nodes=mat.node_tree.nodes
    join=mat.node_tree.links.new
    vc=next(n for n in nodes if n.type=='VERTEX_COLOR')
    em=next(n for n in nodes if n.type=='EMISSION')
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.16,.068,.069,1.)
    drive(mix.inputs[0],'default_value','唇间','min(1,2.7*v)')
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

# Frame, shoulder abduction, forward swing of elbow, forearm pitch & latitude,
# finger axis pitch & latitude, palm roll, shoulder rise, extension of fingers.
action=[
 (1,15,8,  8,-2,  4,-4,-70,0,0),
 (9,14,9,  8,-1,  4,-4,-70,0,0),
 (14,16,15, 15,-4,  8,-5,-72,-1,0),
 (20,26,26, 44,-11, 29,-17,-75,1,.09),
 (25,38,34, 84,-14, 66,-29,-67,3,.29),
 (30,47,39,117,-13, 105,-32,-49,4.4,.54),
 (35,56,35,137,-4,  137,-22,-28,5.2,.79),
 (40,63,29,151,4, 161,-11,-15,5.5,.95),
 (45,65,25,155,6, 172,-6,-9,5.,1),
 (50,65,24,156,9.4, 175,8,-4,4.4,.98),
 (53,64,24,155.5,8.5,174,10.5,-3,4.2,.97),
 (59,63,26,154,3.4,172,-12,-11,3.8,.94),
 (62,63,26,154,4,171,-15,-12,3.9,.93),
 (69,64,25,155,9.2,175,8,-4,4.6,1),
 (71,64,25,155,9.2,175,10,-4,4.6,1),
 (78,63.5,27,154,4,172,-10,-11,4.1,.94),
 (81,63.5,27,154,4.5,172,-13.5,-12,4,.94),
 (88,64,25,155,9,174,6.5,-5,4.3,.98),
 (90,64,25,155.5,8.5,174,7.5,-5,4.3,.98),
 (97,63,26,154,4.8,173,-8,-10,3.7,.92),
 (100,62,28,152,5,171,-7,-13,3.3,.89),
 (105,57,33,143,4,160,-2,-21,2.4,.79),
 (111,47,39,120,-2,140,-9,-45,1,.54),
 (116,35,35,84,-9,102,-19,-65,0,.26),
 (122,21,26,31,-6,50,-14,-74,-.6,.05),
 (128,14.8,10,8,-2,6,-4,-70,-.15,0),
 (133,15,8,8,-2,4,-4,-70,0,0)]
def frame3(pitch,lat,roll):
    t=np.array([sin(lat),-cos(lat)*sin(pitch),-cos(lat)*cos(pitch)])
    w=np.array([-cos(lat),-sin(lat)*sin(pitch),-sin(lat)*cos(pitch)])
    d=-np.cross(t,w)
    return t,cos(roll)*w+sin(roll)*d,cos(roll)*d-sin(roll)*w

def arm_pose(f,right=True):
    if right:
        row=interpolate(action,float(f))
        # Leave a narrow band of daylight between thumb and ear fin.
        row[3]-=1.8*ease((f-31)/12)*ease((113-f)/10)
    else:
        row=interpolate([(1,14,8,8,-1,3,-4,-68,0,0),(39,12,10,10,2,5,0,-67,-1.1,0),
                         (83,12.5,10,11,3,7,2,-68,-1.35,0),(133,14,8,8,-1,3,-4,-68,0,0)],float(f))
    a,b,p,l,h,k,r=np.deg2rad(row[:7])
    lift,opened=row[7:]
    S=np.array([-61.5,3.-.55*lift,-267.+lift])
    U=np.array([-sin(a)*cos(b),-sin(a)*sin(b),-cos(a)])
    E=S+111.5*U
    F,_,_=frame3(p,l,r)
    T,Wd,D=frame3(h,k,r)
    P=E+121.*F
    if right:
        # Swivel the elbow around the shoulder-wrist line. This retains the
        # fingertip arcs and both bone lengths while bringing the elbow in.
        reach=unitv(P-S)
        elbow_axis=np.cross(reach,U)
        ang=radians(10.5)*ease((f-14)/25)*ease((124-f)/24)
        U=unitv(U*cos(ang)+elbow_axis*sin(ang)+reach*np.dot(reach,U)*(1.-cos(ang)))
        E=S+111.5*U
        F=unitv(P-E)
    # Split the change in direction between the wrist and the cuff.
    C=unitv(.81*F+.19*T)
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
    a=b-radians(57.)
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
    for f in range(1,134,2):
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
    setmesh(palm,handmesh(0))
    raised=palm.shape_key_add(name='Basis',from_mix=False)
    unfurl=palm.shape_key_add(name='指尖舒展',from_mix=False)
    unfurl.data.foreach_set('co',handmesh(1).astype('f').ravel())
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
    frames=list(range(1,134,2)) if right else [1,17,31,39,64,83,103,119,133]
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
    for f in range(1,134):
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
        if right:
            unfurl.value=float(opened)
            unfurl.keyframe_insert('value',frame=f)
    print('CHECK arm',side,keys.key_blocks[-1].frame,flush=True)
animate_arm(True)
animate_arm(False)

def pose(ctrl,keys):
    loc=ctrl.location.copy()
    for f,rx,ry,rz,*offset in keys:
        ctrl.rotation_euler=tuple(radians(a) for a in (rx,ry,rz))
        ctrl.location=loc+Vector(np.asarray(offset or (0,0,0))*unit)
        ctrl.keyframe_insert('rotation_euler',frame=f,group='旋转')
        ctrl.keyframe_insert('location',frame=f,group='位置')
    ctrl.animation_data.action.name=ctrl.name

pose(body,[(1,.4,-.5,.5),(10,.22,-.56,.42,0,0,2),
           (19,1.,-.15,1.2,0,-.3,-2),(35,1.2,.7,3.8,2,-1,1),
           (46,.85,1.,4.3,3,-1,2.3),(65,1.1,.85,4.7,3,-2,1),
           (79,1.4,.6,4.6,3,-3,-1.5),(93,1.1,.62,4.1,3,-2,.6),
           (105,1.35,.16,3.1,2,-1,-1),(118,.75,-.64,1.4,0,0,-.7),
           (128,.35,-.55,.4),(133,.4,-.5,.5)])
pose(head,[(1,.35,-.35,.5),(9,-.55,-.95,.1,0,0,2),(15,1.1,-1.6,-.32,0,0,-1),
           (22,-.34,-2.45,-1.,-.6,0,1),(32,-1.4,.55,-1.8,-1,0,2.4),
           (41,-.7,3.8,-2.65,1,0,1.5),(52,.75,7.9,-3.1,4,0,-.2),
           (60,.08,7.15,-2.85,4,0,.7),(69,1.1,7.7,-3.2,5,0,-.4),
           (78,3.2,10.2,-3.5,7,-2,-3),(85,2.36,9.65,-3.4,6,-1,-1.3),
           (96,-.9,7.1,-3.,4,0,2),(104,-.46,5.86,-2.3,3,0,1.4),
           (115,1.51,1.7,-1.2,1,-1,-1.8),(126,.18,-.68,.4),(133,.35,-.35,.5)])
pose(hair,[(1,0,0,0),(16,-.3,.29,.04),(25,.24,-.32,-.06),(44,.25,-1.9,.18),
           (55,-.36,.18,-.19),(68,-.14,-.38,0),(78,-.4,-1.3,.18),(87,.46,.59,.05),
           (105,.15,.78,-.08),(119,-.35,1.25,0),(128,.18,-.42,0),(133,0,0,0)])
pose(crest,[(1,0,0,0),(13,.21,.71,0),(19,-.94,.67,.11),(27,.5,-.1,0),
            (43,.3,-2.6,-.12),(54,-.8,1.32,.26),(61,.16,-.26,.06),(75,-1.2,-1.2,-.17),
            (83,.5,.71,0),(94,.31,.82,.24),(110,-.94,1.34,0),(120,.2,1.12,0),
            (128,.3,-.52,.07),(133,0,0,0)])
for sign,fin in fins.items():
    pose(fin,[(1,0,0,0),(14,-.4,.34*sign,0),(26,.04,-.27*sign,0),(47,.26,-.85*sign,.09),
        (56,-.24,.44*sign,0),(74,-.4,-.54*sign,.2),(86,.41,.5*sign,0),
        (115,-.48,.5*sign,0),(124,.16,-.26*sign,0),(133,0,0,0)])
def expression(name,keys):
    for f,v in keys:
        head[name]=float(v)
        head.keyframe_insert(data_path='["'+name+'"]',frame=f,group='神情')
expression('眨眼',[(1,0),(10,0),(12,.42),(13,.86),(14,1),(15,.96),(17,.34),(20,0),
    (112,0),(114,.36),(116,1),(117,.92),(119,.3),(122,0),(133,0)])
expression('眯眼',[(1,0),(23,0),(36,.045),(48,.08),(57,.11),(65,.12),(69,.19),
    (73,.73),(75,1),(84,1),(87,.75),(91,.21),(95,.085),(108,0),(133,0)])
expression('微笑',[(1,.21),(8,.24),(14,.35),(23,.61),(36,.81),(43,.88),(52,.96),
    (61,.94),(69,.97),(77,1),(89,.98),(98,.9),(108,.83),(117,.69),(126,.38),(133,.21)])
expression('唇间',[(1,0),(39,0),(43,.12),(48,.9),(51,.94),(56,.11),(58,.07),
    (63,.82),(66,.81),(71,.38),(78,0),(133,0)])
expression('抬眉',[(1,.05),(10,.42),(14,.16),(22,.51),(35,.27),(43,.41),
    (51,.31),(64,.36),(77,.08),(91,.29),(106,.14),(115,.03),(121,.24),(133,.05)])
for ctrl in [head,body,crest,hair,*fins.values()]:
    for fc in ctrl.animation_data.action.fcurves:
        for p in fc.keyframe_points:
            p.interpolation='BEZIER'
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
        fc.update()
for f,title in [(1,'相视'),(14,'眨眼'),(20,'抬右手'),(43,'掌心向前'),(50,'拜'),(63,'拜 '),
                (76,'弯眼笑'),(92,'回望'),(102,'落手'),(116,'轻点头'),(132,'停留')]:
    sc.timeline_markers.new(title,frame=f)
cam=old.camera.copy()
cam.data=cam.data.copy()
cam.name='Lens  |  Gentle wave'
controls.objects.link(cam)
sc.camera=cam
cam.data.type='ORTHO'
cam.rotation_euler=(pi/2,0,0)
cam.data.passepartout_alpha=1.
for f,x,h,w in [(1,-4,205,501),(12,-4,205,501),(46,-22,198,475),(85,-24,196,470),(100,-22,197,474),(128,-4,205,501),(133,-4,205,501)]:
    cam.location=W((x,-2010,-h))
    cam.data.ortho_scale=w*SCALE
    cam.keyframe_insert('location',frame=f)
    cam.data.keyframe_insert('ortho_scale',frame=f)

def daylight():
    x,z=np.meshgrid(np.linspace(-298,298,187),np.linspace(0,430,135))
    b=np.clip(.3-.43*x/270+.3*z/414,0,1)
    rgb=np.array([249.,242.,224.])+b[...,None]*[-64.,-24.,-12.]
    # Diffuse daylight across a pale blue-green wall.
    def glow(c):
        nonlocal rgb
        rgb+=(np.array([255.,252.,239.])-rgb)*c[...,None]
    glow(.36*bell((x+12)/210)*bell((z-176)/208))
    glow(.24*bell((x-.48*z+260)/29)+.13*bell((x-.48*z+214)/10))
    glow(.30*bell((x-.51*z-82)/53))
    for cx,cy,r,intensity in [(-211,87,30,.31),(-162,50,12,.26),(-248,167,19,.15),
                    (-201,293,38,.22),(-137,338,13,.25),(-113,313,9,.2),
                    (168,115,22,.44),(216,189,38,.29),(147,160,10,.37),
                    (104,30,16,.22),(148,315,40,.35),(79,344,11,.28)]:
        glow(intensity*ease((r*1.52-np.hypot(x-cx,z-cy))/(r*.92)))
    back=surface('Light  |  Sea glass',W(np.stack((x,x*0+420,-z),axis=-1)),rgb,controls,bpy.data.materials['01   Face & neck'])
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
        sp.region_3d.view_camera_zoom=50*(2*math.sqrt(.88*min(1.,(4/3)/aspect))-math.sqrt(2))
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
    sc.render.resolution_percentage=80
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
    sc.frame_set(51)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
