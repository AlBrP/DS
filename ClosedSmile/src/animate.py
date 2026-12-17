"""Run in Blender 4.3.2 on FaceSize/DS_Girl_FaceSize.blend, in background mode."""
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / "FaceSize" / "DS_Girl_FaceSize.blend"
target = base / "DS_Girl_ClosedSmile.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Closed Smile')
bpy.context.window.scene = sc
sc.render.engine = 'CYCLES'
sc.cycles.samples = 24
sc.cycles.preview_samples = 4
sc.cycles.max_bounces = 0
sc.cycles.transparent_max_bounces = 32
sc.cycles.filter_width = 1.35
sc.cycles.use_denoising = False
sc.cycles.use_adaptive_sampling = False
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'Standard'
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.resolution_percentage = 100
sc.render.image_settings.color_mode = 'RGB'
sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, 121
sc.render.filepath = '//frames/Smile_'
sc.world = old.world.copy()
sc.world.name = 'Smile | daylight'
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
head = control('02  |  眨眼 · 歪头 · 闭嘴笑',world(0,0,690))
hair = control('03  |  发尾跟随',world(0,12,458),head)
crest = control('04  |  呆毛回弹',world(1,-60,154),head)
fins = {s:control('05  |  耳鳍 '+str(s),world(s*211,6,525),head) for s in [-1,1]}
for name in ('眯眼','眨眼','微笑','抬眉'):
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
        # Soft, unoutlined silhouettes as in the reference viewport.
        for mod in list(ob.modifiers):
            if mod.name.startswith("Ink |"):
                ob.modifiers.remove(mod)
        actors[name]=ob
        if idx in (1,2) or src.data.shape_keys or name in collar_hair:
            ob.data=src.data.copy()
            ob.data.name='Act  |  '+name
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
    mat.name='Smile | cheek warmth'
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
    drive(v.inputs[1],'default_value','微笑','0.115*v*v')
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
    return 562-5.4*t*t if blink else 545+18*t*t-1.8*t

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
    if n.startswith('Nose'): return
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
    if n.startswith('Mouth'):
        prop='微笑'
        t=u*2-1
        xx=36*t
        hh=685-11.9*t*t-.45*t+.36*np.exp(-(t/.34)**2)
        depth=2.9+1.9*np.sin(np.pi*u)
        w=1.28+.68*np.exp(-(t/.32)**2)
    elif n.startswith('Flush'):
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

def pose(ctrl,keys):
    loc=ctrl.location.copy()
    for f,rx,ry,rz,*delta in keys:
        ctrl.rotation_euler=tuple(math.radians(a) for a in (rx,ry,rz))
        ctrl.location=loc+Vector(np.asarray(delta or [0.,0.,0.])*unit)
        ctrl.keyframe_insert('rotation_euler',frame=f,group='旋转')
        ctrl.keyframe_insert('location',frame=f,group='位置')
    ctrl.animation_data.action.name=ctrl.name

# Pose keys fitted from screen-space tracks in the 24 fps, 121-frame reference.
# The head is in world space to keep the measured inclination independent
# of the collar's small counter-motion. The neck hook blends between them.
pose(body,[(1,0,0,0),(12,.04,.01,.04,0,0,-2.1),(21,.1,0,.02,0,0,-3.4),
           (29,.03,-.05,0,-.6,0,0),(41,-.14,.06,0,.45,0,4.4),
           (54,-.08,-.16,0,-.4,0,3.7),(61,.04,.05,.12,.6,0,1.6),
           (68,.14,.54,.29,.8,0,-1.8),(74,.03,.43,.26,.9,0,-.35),
           (85,-.12,.56,.25,.8,0,.15),(96,-.03,.48,.2,1,0,0),
           (109,.09,.39,.18,.85,0,-.2),(121,0,.42,.14,1,0,-.6)])
pose(head,[(1,0,0,0),(14,-1.16,.01,-.01,.52,0,.7),(18,-.86,0,.1,.5,0,.2),
           (25,1.49,-.04,.16,-.7,0,-1.3),(29,.45,-.13,-.04,-1,0,.6),
           (34,-2.16,-.21,-.16,-.02,0,3.04),(40,-3.12,-.22,-.19,1.6,0,4.35),
           (48,-1.99,-.08,.04,-1.1,0,3.8),(53,-2.97,.5,-.12,-2,0,5.15),
           (56,-3.81,.04,-.13,-3.15,0,5.46),(60,-3.27,-2.52,.07,-7.4,0,4.35),
           (63,-2.19,-6.7,.15,-12.9,0,2.15),(66,-.88,-11.06,-.06,-14.5,0,-1.2),
           (69,-.26,-12.63,-.66,-11.8,0,-1.16),(73,-1.13,-11.35,-1.1,-11,0,-.4),
           (79,-2.09,-9.63,-.9,-9.15,0,.13),(85,-1.64,-9.8,-.94,-6.47,0,-.41),
           (94,-.86,-9.97,-.81,-9.35,0,-1.02),(101,-1.2,-10,-.75,-11.05,0,-.73),
           (113,-2.22,-9.68,-.76,-10.85,0,-.25),(121,-1.64,-9.67,-.78,-10.36,0,-1.03)])
pose(hair,[(1,0,0,0),(19,.35,0,.2),(28,-.55,.3,-.2),(40,.26,-.2,.1),
           (55,.36,.12,.1),(64,.84,-2.65,-.6),(72,-.96,3.42,.21),
           (81,.58,.38,-.21),(94,0,1.82,.04),(112,-.13,1.24,0),(121,.2,1.5,0)])
pose(crest,[(1,0,0,0),(13,.5,.3,-.2),(26,-1.4,-1,.5),(35,.78,.53,-.1),
            (46,-.45,-.12,.02),(55,.19,.44,-.3),(63,1.4,3.3,-.3),(69,.3,-1.36,.1),
            (75,-1.05,1.92,-.45),(85,.24,-.48,.05),(98,.05,.28,.05),
            (112,.17,-.24,0),(121,-.14,.03,0)])
for sign,fin in fins.items():
    pose(fin,[(1,0,0,0),(21,-.3,-.2*sign,0),(28,.16,.34*sign,0),
              (37,-.13,.23*sign,0),(54,0,.5,0),(62,-.24,1.15,.1),
              (69,.12,-.68,0),(79,.1,.74,0),(96,-.1,-.25,.15),(121,0,.06,0)])
for prop,keys in (
        ('眨眼',[(1,0),(19,0),(21,.19),(22,.43),(23,.78),(24,1),(25,1),
                 (26,.835),(27,.62),(28,.36),(30,.048),(32,0),(121,0)]),
        ('眯眼',[(1,0),(54,0),(58,.042),(60,.118),(62,.424),
                 (64,.786),(65,.949),(66,1),(121,1)]),
        ('微笑',[(1,0),(19,0),(23,.092),(25,.19),(28,.42),(35,.565),(43,.568),
                 (51,.584),(58,.565),(62,.62),(66,.92),(69,1),
                 (79,.95),(91,.973),(110,.955),(121,.97)]),
        ('抬眉',[(1,0),(15,.09),(24,0),(33,.38),(42,.11),(55,.26),(65,.04),
                 (72,.25),(83,.13),(106,.17),(121,.15)])):
    for f,k in keys:
        head[prop]=float(k)
        head.keyframe_insert(data_path='["'+prop+'"]',frame=f,group='表情')
for act in bpy.data.actions:
    for curve in act.fcurves:
        for kp in curve.keyframe_points:
            kp.interpolation='BEZIER'
            kp.handle_left_type=kp.handle_right_type='AUTO_CLAMPED'
        curve.update()
for f,title in [(1,'正视'),(24,'眨眼'),(36,'浅笑'),(55,'向左歪头'),(66,'眯眼'),(79,'回弹'),(101,'停留')]:
    sc.timeline_markers.new(title,frame=f)

cam=old.camera.copy()
cam.data=cam.data.copy()
cam.name='Lens  |  Smile'
controls.objects.link(cam)
sc.camera=cam
cam.data.type='ORTHO'
cam.rotation_euler=(math.pi/2,0,0)
cam.data.passepartout_alpha=1.
cam.location=world(4.5,-8000,544.5)
cam.data.ortho_scale=1600*unit

def background():
    # A curved colour gradient with a warm centre behind the performance.
    x,h=np.meshgrid(np.linspace(-830,830,65),np.linspace(-370,1450,65))
    fall=(x/800)**2+((h-456)/778)**2
    rgb=np.array([208.,214.,218.])-fall[...,None]*np.array([25.,21.,20.])
    c=((np.maximum(rgb,1)/255+.055)/1.055)**2.4
    mesh=bpy.data.meshes.new('Pearl | backdrop')
    grid=np.arange(x.size).reshape(x.shape)[:-1,:-1].ravel()
    mesh.from_pydata(world(x,1200,h).reshape(-1,3).tolist(),[],
                     np.stack((grid,grid+65,grid+66,grid+1),axis=-1).tolist())
    mesh.update()
    a=mesh.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='POINT')
    a.data.foreach_set('color',np.column_stack((c.reshape(-1,3),np.ones(x.size))).astype('f').ravel())
    mesh.materials.append(bpy.data.materials['01   Face & neck'])
    ob=bpy.data.objects.new('Smile | backdrop',mesh)
    controls.objects.link(ob)
    ob.hide_select=True
    ob.hide_viewport=True
background()
sc.frame_set(1)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces.active
        sp.camera=cam
        sp.region_3d.view_perspective='CAMERA'
        # Fit the 16:9 reference framing inside the workspace.
        aspect=max(1., area.width/max(1,area.height))
        sp.region_3d.view_camera_zoom=50*(2*math.sqrt(.87*min(1.,(16/9)/aspect))-math.sqrt(2))
        sp.region_3d.view_camera_offset=(0.,0.)
        sp.region_3d.view_location=world(0,-68,535)
        sp.region_3d.view_distance=.52
        sp.overlay.show_overlays=False
        sp.shading.type='SOLID'
        sp.shading.light='FLAT'
        sp.shading.color_type='VERTEX'
        sp.shading.background_type='VIEWPORT'
        sp.shading.background_color=(.59,.65,.69)
    elif area.type=='PROPERTIES':
        area.spaces.active.context='OBJECT'
for ob in bpy.context.selected_objects:
    ob.select_set(False)
head.select_set(True)
bpy.context.view_layer.objects.active=head
bpy.context.view_layer.update()
if args:
    folder=Path(args[0])
    sc.render.resolution_percentage=100
    sc.cycles.samples=5
    for f in args[1:]:
        sc.frame_set(int(f))
        sc.render.filepath=str(folder/('pose'+f+'.png'))
        bpy.ops.render.render(write_still=True,scene=sc.name)
else:
    if target.exists():raise FileExistsError(target)
    # Sound is packed, so playback works without the original download.
    audio=base/'src'/'Piano.wav'
    if audio.exists():
        track=sc.sequence_editor_create().sequences.new_sound('参考钢琴',str(audio),1,1)
        track.sound.pack()
        track.sound.filepath='//src/Piano.wav'
        sc.render.use_sequencer=True
        sc.sync_mode='AUDIO_SYNC'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
