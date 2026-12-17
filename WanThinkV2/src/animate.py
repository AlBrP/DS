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
target = base / "DS_Girl_WanThinkV2.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
old = bpy.data.scenes['DS  01  |  Model']
sc = bpy.data.scenes.new('DS  00  |  Wan Think II')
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
sc.render.filepath = '//frames/ThinkV2_'
sc.world = old.world.copy()
sc.world.name = 'Think | daylight'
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
for name in ('视线','思索','疑惑','抿嘴','眯眼','眨眼','微笑','抬眉','唇间'):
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
    mat.name='Think | cheek warmth'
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
    drive(v.inputs[1],'default_value','微笑','0.096*v*v')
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

def gaze(ob,p):
    # Reproject the existing painted eye in face coordinates. Moving the
    # iris in this space keeps the eyelid contour fixed as the gaze shifts.
    x,y,h=p.T
    side=np.sign(x.mean())
    cols,rows=156,90
    grid=h.reshape(rows,cols)
    orig=np.empty((len(p),4),'f')
    ob.data.color_attributes['Pigment'].data.foreach_get('color',orig.ravel())
    ink=orig.reshape(rows,cols,4)
    band=np.linspace(470.,610.,200)
    atlas=np.ones((len(band),cols,4),'f')
    for i in range(cols):
        for k in range(3):
            atlas[:,i,k]=np.interp(band,grid[:,i],ink[:,i,k])
    # The colour painting originally contained the outer canthus and the
    # cast shadow of the lid. Only the oval of the iris moves with gaze.
    # The two painted irises have slightly different outer radii.
    rows_at=np.array([0,63,78,92,104,116,124,132,140,144,148,151,155,200])
    inner=[52,42,34,32,32,34,37,40,44,48,53,61,73,73] if side<0 else [49,40,33,31,31,32,34,37,41,44,50,60,70,70]
    outer=[95,109,115,117,118,116,113,110,106,102,97,89,76,76] if side<0 else [91,105,111,112,112,110,106,102,97,93,88,80,72,72]
    yy,xx=np.ogrid[:len(band),:cols]
    edge=np.minimum(xx-np.interp(yy,rows_at,inner),np.interp(yy,rows_at,outer)-xx)
    keep=ease((edge+.75)/2.8)*ease((154.-yy)/4.)
    porcelain=((np.array([237.,228.,225.])/255.+.055)/1.055)**2.4
    atlas[:,:,:3]=porcelain+(atlas[:,:,:3]-porcelain)*keep[...,None]
    # The upper lid shadow belongs to the aperture, in fixed mesh space.
    shade=1.-.32*ease((33.-(grid-grid[0]))/17.)
    layer=ob.data.color_attributes.new(name='Lid shade',type='FLOAT_COLOR',domain='POINT')
    layer.data.foreach_set('color',np.repeat(shade.ravel(),4).astype('f'))
    ob.data.color_attributes.active_color=ob.data.color_attributes['Pigment']
    im=bpy.data.images.new('视线 | '+ob.name,width=cols,height=len(band),float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(atlas.ravel())
    im.pack()
    uv=ob.data.uv_layers.new(name='LookUV')
    ix=np.array([l.vertex_index for l in ob.data.loops])
    coords=np.stack(((np.arange(len(p))%cols+.5)/cols,((h-470.)/140.*199.+.5)/200.),axis=-1)
    uv.data.foreach_set('uv',coords[ix].astype('f').ravel())
    mat=ob.data.materials[0].copy()
    ob.data.materials[0]=mat
    nt=mat.node_tree
    out=next(n for n in nt.nodes if n.type=='EMISSION')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.extension='EXTEND'
    tex.location=(-350,0)
    uvnode=nt.nodes.new('ShaderNodeUVMap')
    uvnode.uv_map=uv.name
    uvnode.location=(-950,0)
    shift=nt.nodes.new('ShaderNodeVectorMath')
    shift.operation='ADD'
    shift.location=(-650,0)
    dr=shift.inputs[1].driver_add('default_value',0).driver
    dr.type='SCRIPTED'
    var=dr.variables.new()
    var.name='g'
    var.type='SINGLE_PROP'
    var.targets[0].id=head
    var.targets[0].data_path='["视线"]'
    dr.expression=f'{-.47*side}*(g-.5)'
    # The irises settle a fraction lower as the eyelids press down.
    vertical=shift.inputs[1].driver_add('default_value',1).driver
    vertical.type='SCRIPTED'
    v=vertical.variables.new()
    v.name='p'
    v.type='SINGLE_PROP'
    v.targets[0].id=head
    v.targets[0].data_path='["思索"]'
    vertical.expression='-.033*p*p'
    nt.links.new(uvnode.outputs[0],shift.inputs[0])
    nt.links.new(shift.outputs[0],tex.inputs[0])
    fixed=nt.nodes.new('ShaderNodeVertexColor')
    fixed.layer_name='Lid shade'
    fixed.location=(-330,-300)
    mul=nt.nodes.new('ShaderNodeMixRGB')
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=1.
    mul.location=(-50,0)
    out.location=(160,0)
    nt.links.new(tex.outputs[0],mul.inputs[1])
    nt.links.new(fixed.outputs[0],mul.inputs[2])
    nt.links.new(mul.outputs[0],out.inputs[0])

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
        if not blink:gaze(ob,p)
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
        if not blink:
            # Draw the brow into the bridge, then lift the outer third.
            w0=np.clip((r-36.)/124.,0.,1.)
            brow_h=476.+9.85*np.sin(np.pi*(w0+.047))-27.*ease((w0-.222)/.745)+1.25*s
            # Keep the eyebrow slightly above the skin.
            low=np.stack((x,skin(x,brow_h)-3.4,brow_h),axis=-1)
            morph(ob,p,(low[:,None]+off*[1.0,1.1,1.25]).reshape(-1,3),'思索')
        amount=9.5 if s>0 else 6.5
        hh=h-amount*(.55+.45*np.sin(np.pi*u))
        high=np.stack((x,skin(x,hh)-2.2,hh),axis=-1)
        if not blink: morph(ob,p,(high[:,None]+off).reshape(-1,3),'抬眉')
        xx=x
        hh=(457-10*np.sin(np.pi*u)+12*u) if blink else 456-22*np.sin(np.pi*u)+9*u
        depth=3.
        w=.94
    elif n.startswith('Lid fold'):
        if not blink:
            sink=6.7*(1.-u)**1.5+1.75*np.sin(pi*u)
            hh=h+sink
            crease=np.stack((x,skin(x,hh)-3.,hh),axis=-1)
            morph(ob,p,(crease[:,None]+off*[1.,1.,1.11]).reshape(-1,3),'思索')
        xx=x
        hh=lid(r)-18+3*(u-.5)-(11 if blink else 4)*np.sin(np.pi*u)
        depth=2.1
        w=.84
    elif n.startswith('Upper lashes'):
        if not blink:
            # The outer lash lifts a little while the inner lid presses in.
            sink=2.8*ease((114.-r)/56.)-.82*ease((r-90.)/57.)
            q=rings+off*[0,0,.216]
            q[:,:,2]+=sink[:,None]
            morph(ob,p,q.reshape(-1,3),'思索')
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
    if blink and n.startswith("Brow"):return
    morph(ob,p,shape,prop)

for src in bpy.data.collections['02   Eyes & expression'].objects:
    stroke(actors[src.name],src.name)
    stroke(actors[src.name],src.name,True)

# As in the reference illustration, the shaded brow can be glimpsed
# through the fine fringe. A linked ink pass inherits the live brow keys.
# Only the frontal shot sees it. Both original brows remain on the face.
def brow_ink(ob):
    ink=bpy.data.objects.new(ob.name+' | 透发淡墨',ob.data)
    ob.users_collection[0].objects.link(ink)
    ink.visible_shadow=False
    ink.location=(0.,-.043,0.)
    loc=ink.constraints.new('COPY_LOCATION')
    loc.target=ob
    loc.use_offset=True
    ink.constraints.new('COPY_ROTATION').target=ob
    ink.hide_select=True
    mesh=ink.data
    strength=mesh.color_attributes.new(name='Brow softness',type='FLOAT_COLOR',domain='POINT')
    xx=np.abs(points(ob)[:,0])
    # Feather the two arcs separately, ending short of the gold clip.
    limit=107. if points(ob)[:,0].mean()>0 else 146.
    coverage=.405*ease((xx-54.)/30.)*ease((limit-xx)/26.)
    strength.data.foreach_set('color',np.repeat(coverage,4).astype('f'))
    mesh.color_attributes.active_color=mesh.color_attributes['Pigment']
    mat=bpy.data.materials.new('Ink | brow behind fine hair')
    mat.use_nodes=True
    ink.material_slots[0].link='OBJECT'
    ink.material_slots[0].material=mat
    nt=mat.node_tree
    nt.nodes.clear()
    def node(name,x,y):
        n=nt.nodes.new('ShaderNode'+name)
        n.location=(x,y)
        return n
    link=nt.links.new
    direction=node('NewGeometry',-1100,300)
    axes=node('VectorMath',-880,300)
    axes.operation='DOT_PRODUCT'
    axes.inputs[1].default_value=(0.,-1.,0.)
    link(direction.outputs['Incoming'],axes.inputs[0])
    gate=node('MapRange',-650,300)
    gate.inputs[1].default_value=.992
    gate.inputs[2].default_value=.999
    gate.clamp=True
    link(axes.outputs['Value'],gate.inputs[0])
    coverage=node('VertexColor',-640,50)
    coverage.layer_name='Brow softness'
    mask=node('Math',-400,280)
    mask.operation='MULTIPLY'
    link(gate.outputs[0],mask.inputs[0])
    link(coverage.outputs[0],mask.inputs[1])
    fade=node('Math',-180,280)
    fade.operation='MULTIPLY'
    link(mask.outputs[0],fade.inputs[0])
    drive(fade.inputs[1],'default_value','思索','v')
    mix=node('MixShader',50,100)
    link(fade.outputs[0],mix.inputs[0])
    clear=node('BsdfTransparent',-190,40)
    colour=node('Emission',-190,-140)
    colour.inputs[0].default_value=(.056,.032,.032,1.)
    link(clear.outputs[0],mix.inputs[1])
    link(colour.outputs[0],mix.inputs[2])
    link(mix.outputs[0],node('OutputMaterial',260,100).inputs[0])
for n,ob in actors.items():
    if n.startswith('Brow'):brow_ink(ob)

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
        xx=t*(18.+19.1*smile+4.4*part)+0.*v
        line=680.3+3.6*ease(np.abs(t)*1.12)-.36*t
        happy=683.-7.3*t*t-.84*t+.32*np.exp(-(t/.33)**2)
        arc=line*(1.-smile)+happy*smile
        width=(3.13+1.06*smile)*a**.47*(1.-(.37+.60*smile)*np.exp(-(t/.285)**2))
        # The upper teeth meet the lip line. Open the lower jaw along
        # a separate round arc and preserve the corners of the smile.
        upper=676.3+2.4*a**.6-.84*t
        hh=arc+(v-.5)*width+part*(upper-happy+v*18.4*a**.65)
        return np.stack((xx,skin(xx,hh)-1.36,hh),axis=-1)
    p=shape(0,0)
    # The final smile shows a thin row of white teeth.
    enamel=ease((v-.036)/.13)*ease((1.-v)/.17)*ease((.99-np.abs(t))/.23)
    red=np.array([110.,64.,63.])+enamel[...,None]*[143.,177.,168.]
    mouth=surface('Act  |  Smile on cheek plane',origin+p*axes,red,oldmouth.users_collection[0],mat)
    attach(mouth,head)
    # An uneven press precedes the short, high arch of the tight pout.
    def purse(narrow):
        a=np.maximum(0.,1.-t*t)
        if narrow:
            xx=14.55*t+1.0+0.*v
            hh=653.8+9.16*(1.-a**1.48)-.44*t
            width=3.55*a**.38
        else:
            xx=18.15*t+1.5+0.*v
            hh=674.25+6.05*(1.-a**1.65)-.64*t
            width=3.86*a**.41*(1.-.13*np.exp(-((t+.04)/.26)**2))
        hh=hh+(v-.5)*width
        return np.stack((xx,skin(xx,hh)-1.6,hh),axis=-1)
    morph(mouth,p,purse(False),'疑惑')
    morph(mouth,p,purse(True),'抿嘴')
    # Short, warm dimples below the pressed lower lip.
    for sign in [-1,1]:
        u,w=np.meshgrid(np.linspace(0.,1.,17),np.linspace(-1.,1.,7))
        x=1.+sign*(3.1+3.6*u)+w*1.32*np.sin(pi*u)**.55
        h=669.7+5.05*u
        dst=np.stack((x,skin(x,h)-1.45,h),axis=-1)
        src=dst.copy()
        src[...,0]-=w*1.32*np.sin(pi*u)**.55
        src[...,2]+=24.
        src[...,1]=skin(src[...,0],src[...,2])+3.0
        crease=surface('Act  |  Lower lip '+str(sign),origin+src*axes,
                       np.broadcast_to([201.,152.,142.],src.shape),oldmouth.users_collection[0],mat)
        attach(crease,head)
        morph(crease,src,dst,'抿嘴',expr='v')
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
    mat.name='Think | lip shading'
    mouth.data.materials[0]=mat
    nodes=mat.node_tree.nodes
    join=mat.node_tree.links.new
    vc=next(n for n in nodes if n.type=='VERTEX_COLOR')
    em=next(n for n in nodes if n.type=='EMISSION')
    mix=nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=(.13,.050,.050,1.)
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

# Paths sampled in 1280x720 reference pixels. n is zero based.
px=2.153
cx=641.
cy=360.-212.5*px
def torso(n):
    off,rise=interpolate([(0,0,0),(3,-1,0),(7,-5,2),(11,-9,5.5),(14,-10,6.6),(18,-9,4.6),(24,-9,5.2),
        (32,-12,5.2),(38,-13,5.7),(44,-10,5.6),(49,-6,4.3),(54,-8,5.),(61,-7,4.5),(73,-8,5.),(81,-7,4.8),
        (90,-2,6.5),(96,-1,7.5),(100,-4,9.),(104,-6,2.8),(110,-5,6.8),(115,-4.5,5.4),(120,-5,5.8)],float(n))
    return math.atan(off/(px*211)),rise/px
def unproject(n,x,y,d):
    lean,dz=torso(n)
    pivot=.945/SCALE-957.
    u=(x-cx)/px
    z=(cy-y)/px-pivot-dz
    return np.array([u*cos(lean)-z*sin(lean),d,pivot+u*sin(lean)+z*cos(lean)])
# Hand at the chin. The elbow tucks in while the index is still extending.
reaching=[
 (0,390,944,-56,12,-18,-58,0),
 (2,398,920,-87,28,-8,-50,0),
 (3,424,842,-141,45,10,-49,.04),
 (4,463,742,-158,56,26,-53,.13),
 (5,498,678,-160,62,45,-64,.23),
 (6,527,614,-150,83,57,-87,.35),
 (7,553,559,-136,121,59,-123,.52),
 (8,571,508,-125,152,55,-154,.65),
 (9,578,472,-110,174,48,-180,.73),
 (10,580,455,-94,185,43,-186,.82),
 (12,586,449,-83,194,36,-188,.89),
 (15,592,454,-82,199,29,-184,.98),
 (18,593,462,-83,201,27,-182,1.),
 (23,592,458,-83,201,26,-182,1.),
 (28,592,458,-83,201,26,-182,1.),
 (33,579,450,-83,199,26,-180,1.),
 (38,576,450,-83,199,26,-180,1.),
 (43,581,453,-83,199,27,-180,1.),
 (48,605,465,-85,200,27,-184,1.),
 (52,598,463,-84,200,27,-184,1.),
 (58,602,464,-85,200,27,-184,1.),
 (63,593,462,-84,200,27,-184,1.),
 (69,589,460,-83,200,26,-183,1.),
 (80,589,461,-83,200,26,-183,1.),
 (85,594,460,-83,200,26,-183,1.),
 (91,599,453,-82,199,28,-184,1.),
 (96,596,450,-82,199,27,-184,1.),
 (100,594,452,-83,199,26,-184,1.),
 (104,593,472,-84,198,26,-183,1.),
 (109,591,461,-83,198,25,-183,1.),
 (115,592,464,-83,198,25,-183,1.),
 (120,592,463,-83,198,25,-183,1.)]
# Supporting hand. The path moves across the torso before it rolls up.
clasp=[
 (0,891,944,-56,12,-18,-45,0),
 (3,890,925,-74,17,-12,-41,0),
 (4,866,896,-107,29,-3,-38,.05),
 (5,822,853,-127,37,8,-33,.09),
 (6,794,794,-144,51,23,-28,.14),
 (7,733,749,-145,59,39,-23,.2),
 (8,666,707,-135,61,55,-23,.3),
 (9,619,683,-132,55,70,-27,.43),
 (10,590,673,-123,42,81,-31,.59),
 (12,565,667,-111,17,92,-32,.75),
 (14,557,663,-107,5,97,-31,.87),
 (18,551,663,-105,2,98,-30,1.),
 (25,554,662,-105,0,97,-30,1.),
 (35,549,660,-105,0,97,-30,1.),
 (43,552,660,-105,0,97,-30,1.),
 (49,559,666,-104,2,97,-30,1.),
 (58,558,665,-104,2,97,-30,1.),
 (73,556,663,-104,0,97,-30,1.),
 (82,556,664,-104,0,97,-30,1.),
 (94,570,655,-105,2,97,-30,1.),
 (99,565,656,-105,1,97,-30,1.),
 (104,558,668,-105,1,97,-30,1.),
 (110,558,661,-105,1,97,-30,1.),
 (120,558,662,-105,1,97,-30,1.)]
def frame3(pitch,lat,roll):
    t=np.array([sin(lat),-cos(lat)*sin(pitch),-cos(lat)*cos(pitch)])
    w=np.array([-cos(lat),-sin(lat)*sin(pitch),-sin(lat)*cos(pitch)])
    d=-np.cross(t,w)
    return t,cos(roll)*w+sin(roll)*d,cos(roll)*d-sin(roll)*w
def arm_pose(f,right=True):
    n=float(f-1)
    x,y,dep,h,k,r,opened=interpolate(reaching if right else clasp,n)
    if right:
        follow=ease((n-8.)/6.)
        dep+=5.*follow
        h+=1.45*follow
        r+=17.*follow
        dep-=2.8*follow
        k+=2.5*follow
        x+=4.*follow-2.5*bell((n-49.)/16.)
        y-=4.1*follow+1.3*bell((n-50.)/8.)
        y+=4.9*bell((n-34.)/8.)+.9*bell((n-92.)/7.)
        y-=3.2*ease((n-12.)/5.)+3.0*bell((n-49.)/14.)-5.5*bell((n-12.)/2.)
    else:
        k-=17.5*ease((n-7.)/5.)
        r-=34.*ease((n-7.)/6.)
        y+=8.*ease((n-10.)/4.)
        dep+=.5*ease((n-12.)/5.)
    if right:
        # The knuckle travels less than the chin, with a slight delay.
        dx,dy=interpolate([(0,0,0),(12,0,0),(17,0,3),(32,0,2),(40,0,3),
            (44,-10,4),(49,4,5),(51,-1,6),(54.5,-20,7),(56,-17,7),
            (60,3,7),(65,-10,8),(71,-4,6),(80,-4,6),(90,-1,4),(98,0,0),(120,0,0)],n)
        x+=dx
        y+=dy
    P=unproject(n,x,y,dep)
    if not right:P[0]*=-1
    lift=(4. if right else 2.)*opened+3.*bell((n-8.)/4.)
    S=np.array([-61.5+3.*opened,3.-10.*opened,-267.+lift])
    # Allow the shoulder girdle to protract during the fold.
    tuck=ease((n-6.)/8.)
    S[1]-=tuck*(5. if right else 4.)
    S[2]+=tuck*(.2 if right else .6)
    S[0]+=tuck*2.4
    L=np.linalg.norm(P-S)
    ray=(P-S)/L
    upper=111.5
    fore=121.-(14.5 if right else 3.5)*opened
    if L>upper+fore-1.:
        P=S+ray*(upper+fore-1.)
        L=upper+fore-1.
    a=(L*L+upper**2-fore**2)/(2.*L)
    pole=np.array([-1.+.57*opened,-.01,-.64-.36*opened]) if right else np.array([-.94,-.20,-.75])
    blend=ease((n+1.)/(5. if right else 7.))
    pole=pole*blend+np.array([-.46,-.18,-1.])*(1.-blend)
    bend=unitv(pole-ray*np.dot(ray,pole))
    E=S+ray*a+bend*math.sqrt(max(0.,upper**2-a*a))
    E[2]+=tuck*(10.5 if right else 7.)
    E[0]+=tuck*(-4. if right else 4.)
    E[1]-=tuck*(6. if right else 5.)
    U=unitv(E-S)
    F=unitv(P-E)
    T,Wd,D=frame3(*np.deg2rad([h,k,r]))
    C=unitv(.75*F+.25*T)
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
    rail+=ease(-s/111.5)[...,None]*(111.5-np.linalg.norm(E-S))*U
    rail+=ease(s/98.)[...,None]*(np.linalg.norm(P-E)-121.)*F
    rail+=weight[...,None]*23.*(F-C)
    r+=ease((s-87.)/11.)*(.8-1.7*np.sqrt(np.maximum(0.,1.-(normal@V)**2)))
    q=rail+normal*r[...,None]
    # Extra sleeve cap as the shoulder raises.
    q[:,:,2]-=1.7*opened*bell((s+107.)/17.)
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
    for f in range(1,122,2):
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
        n=float(f-1)
        amt=interpolate(reaching if right else clasp,n)[-1]
        w=local_w.copy()
        t=local_t.copy()
        dep=local_d.copy()
        grip=ease((n-3.)/6.) if right else ease((n-8.)/10.)
        curl=ease((n-11.8)/5.)
        finish=ease((n-97.)/6.)
        for i in range(4):
            which=slice(545+217*i,545+217*(i+1))
            t0=[31.9,32.55,31.65,30.08][i]
            d0=[2.1,1.17,-.15,-1.75][i]
            extent=[68.31,67.35,61.65,55.68][i]-t0
            v=np.clip((local_t[which]-t0)/extent,0.,1.)
            if right:
                if i==0:
                    flex=.04+.059*curl+.061*finish
                    # Set each hinge separately, crossing the jaw with the
                    # middle phalanx and bringing the fingertip down to meet it.
                    extend=ease((n-5.)/5.)
                    for pivot,angle in [(.68,.04*extend+1.01*curl+.16*finish),
                                        (.43,.09*extend+.76*curl+.28*finish),
                                        (.02,.19*extend-.13*curl)]:
                        a=angle*ease((v-pivot+.12)/.26)
                        axis=t0+extent*pivot
                        u,z=t[which]-axis,w[which]+12.8
                        t[which]=axis+np.cos(a)*u-np.sin(a)*z
                        w[which]=-12.8+np.cos(a)*z+np.sin(a)*u
                    dep[which]-=(1.6*curl+1.1*finish)*v
                else:
                    flex=.13+grip*[0,.59,.68,.795][i]
                    w[which]+=v*[0.,.7,-.65,-5.3][i]*grip
            else:
                flex=.09+grip*[.26,.25,.245,.225][i]
                w[which]+=v*amt*[3.8,1.9,.9,-.8][i]
            for pivot,beta in [(.76,51.),(.47,95.),(.016,74.)]:
                tbase=t0+extent*pivot
                dbase=d0+(np.mean(local_d[which][-9:])-d0)*pivot
                a=radians(beta*flex)*ease((v-pivot+.15)/.29)
                u,z=t[which]-tbase,dep[which]-dbase
                t[which]=tbase+np.cos(a)*u+np.sin(a)*z
                dep[which]=dbase+np.cos(a)*z-np.sin(a)*u
        thumb=slice(1413,None)
        ph=ease((local_t[thumb]-12.)/30.)
        if right:
            w[thumb]+=ph*grip*(1.+3.*finish)
            t[thumb]+=ph*grip*(2.0-1.8*finish)
            dep[thumb]+=ph*amt*12.
        else:
            w[thumb]+=ph*amt*2.1
            dep[thumb]+=amt*ph*5.
        return np.stack((w*side,dep,t),axis=-1)*SCALE

    setmesh(palm,handpose(1))
    palm.shape_key_add(name='Basis',from_mix=False)
    bundle=palm.data.shape_keys
    bundle.use_relative=False
    for f in [1,4,6,8,10,12,13,14,15,16,17,18,20,29,45,80,96,98,100,102,104,108,121]:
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
        rgb-=edge[:,None]*[20.,30.,28.]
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
    frames=list(range(1,19))+list(range(19,122,2))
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

# Timings are in source frames; Blender's frame 1 is source frame 0.
# Tilt, nod and turn of the head with respect to the camera.
look=[
(0,0.,0.,0.),(4,-.5,-.3,0.),(7,-3.2,-1.7,-.4),(10,-6.4,-1.25,-.8),
(13,-8.8,2.25,-.35),(17,-11.8,9.35,1.5),(20,-10.65,8.05,1.45),(25,-10.4,7.15,.9),
(28,-9.75,6.5,-.8),(32,-6.45,4.6,-7.6),(36,-5.1,3.5,-9.4),(39,-4.65,3.7,-9.45),
(41,-4.4,4.,-11.8),(43.65,-3.05,6.45,-16.55),
(46,-2.75,8.75,-6.25),(47,-3.1,9.6,2.45),(49,-3.8,10.95,10.85),
(51,-2.9,11.55,.55),(52,-1.95,11.9,-7.),(54.25,-.82,11.65,-16.95),
(56,-1.15,12.45,-11.7),(57.5,-2.25,12.55,-1.15),(59.55,-3.25,12.75,7.45),
(61,-3.,13.,3.45),(62.5,-2.3,13.1,-4.65),(65,-1.65,12.45,-11.68),
(67,-2.25,12.,-7.65),(70,-3.,10.5,-3.15),(74,-3.05,10.15,-3.35),
(79,-3.05,10.3,-3.8),(82,-2.,9.5,-2.55),(85,2.35,7.1,.55),
(89,8.55,4.9,2.75),(92,9.95,4.85,2.95),(96,9.35,3.45,2.5),(98,5.6,-1.9,1.8),
(100,1.6,-3.7,.15),(101,.9,-2.,0.),(104,-.1,3.3,-.4),(107,.2,.1,-.7),
(110,.4,-1.1,-.6),(114,.2,.1,-.4),(120,.3,-.1,-.4)]
def rot(ob,values,f):
    ob.rotation_euler=tuple(radians(a) for a in values)
    ob.keyframe_insert('rotation_euler',frame=f,group='动作')
initial=body.location.copy()
for n in range(121):
    f=n+1
    tilt,nod,yaw=interpolate(look,float(n))
    lean,dz=torso(n)
    body.location=initial+Vector((0,0,.0018*dz))
    body.keyframe_insert('location',frame=f,group='重心')
    rot(body,(0,math.degrees(lean),0),f)
    lean=tilt-math.degrees(lean)
    rot(cervical,(.42*nod,.51*lean,0.),f)
    rot(head,(.58*nod,.49*lean,yaw),f)
    a,b,c=interpolate(look,float(n-2))-[tilt,nod,yaw]
    rot(hair,(.25*b,.32*a,.18*c),f)
    rot(crest,(.55*b,.62*a,.28*c),f)
    crest.scale=(1.,1.,1.-.06*bell((n-7.)/7.)-.115*bell((n-98.)/8.)-.045*bell((n-111.)/6.))
    crest.keyframe_insert('scale',frame=f,group='弹性')
    for side,fin in fins.items():
        rot(fin,(.34*b,.32*a+side*.23*b,.1*c),f)
def expression(name,keys):
    for n,v in keys:
        head[name]=float(v)
        head.keyframe_insert(data_path='["'+name+'"]',frame=n+1,group='神情')
expression('眨眼',[(0, 0), (5, 0), (9, 0.15), (12, 0.27), (17, 0.308), (21, 0.30), (25, 0.30), (26, 0.56), (27, 1.0), (28, 0.535), (29, 0.145), (31, 0.008), (37, 0.012), (41, 0.036), (43, 0.148), (45, 0.251), (47, 0.316), (49, 0.303), (51, 0.31), (54, 0.342), (56, 0.357), (59, 0.299), (62, 0.324), (65, 0.318), (69, 0.315), (76, 0.294), (80, 0.298), (81, 0.46), (82, 0.89), (83, 0.89), (84, 0.43), (85, 0.17), (89, 0.04), (95, 0.05), (98, 0.06), (99, 0), (120, 0)])
expression('眯眼',[(0,0),(98,0),(99,.65),(100,.95),(101,1.),(120,1.)])
expression('微笑',[(0,0),(96,0),(97,.07),(98,.41),(99,.69),(100,.82),(101,.96),(104,1.),(109,.97),(120,.96)])
expression('唇间',[(0,0),(100,0),(101,.54),(102,.82),(104,1.),(108,.92),(111,.98),(116,.92),(120,.90)])
expression('抬眉',[(0, 0), (10, 0.05), (17, 0.02), (26, 0.035), (30, 0.14), (40, 0.08), (45, 0), (79, 0.01), (85, 0.3), (91, 0.83), (97, 0.75), (100, 0.15), (104, 0.29), (120, 0.21)])
expression('思索',[(0, 0), (4, 0.05), (8, 0.54), (12, 0.91), (17, 1.0), (22, 0.93), (26, 0.97), (28, 0.93), (32, 0.859), (38, 0.88), (42, 0.93), (47, 1.0), (50, 0.98), (54, 1.0), (59, 0.967), (65, 1.0), (72, 0.985), (79, 0.97), (83, 0.62), (89, 0.1), (96, 0.06), (98, 0), (120, 0)])
expression('抿嘴',[(0, 0), (41, 0), (43, 0.085), (45, 0.56), (47, 0.94), (49, 1.0), (52, 0.955), (55, 1.0), (59, 0.97), (63, 0.985), (66, 0.951), (71, 0.875), (78, 0.87), (81, 0.8), (83, 0.42), (85, 0.12), (89, 0), (120, 0)])
expression('疑惑',[(0, 0), (6, 0.12), (11, 0.51), (16, 0.92), (19, 0.96), (24, 0.91), (29, 0.81), (34, 0.7), (41, 0.76), (43, 0.72), (45, 0.29), (47, 0), (78, 0), (81, 0.08), (85, 0.47), (91, 0.17), (96, 0), (120, 0)])
expression('视线',[(0, 0.5), (9, 0.51), (17, 0.53), (25, 0.49), (27, 0.34), (29, 0.065), (32, 0.065), (38, 0.069), (41, 0.04), (43, 0.14), (44, 0.2), (46, 0.47), (48, 0.622), (49, 0.613), (50, 0.51), (51, 0.345), (53, 0.222), (54, 0.197), (55, 0.246), (57, 0.509), (59, 0.615), (60, 0.585), (61, 0.446), (63, 0.325), (65, 0.306), (68, 0.443), (71, 0.452), (80, 0.447), (82, 0.58), (84, 0.754), (87, 0.803), (94, 0.795), (96, 0.789), (98, 0.56), (100, 0.5), (120, 0.5)])
for ob in [body,cervical,head,hair,crest,*fins.values()]:
    ob.animation_data.action.name=ob.name
for n,title in [(0,'注视'),(4,'抬手'),(12,'托腮'),(17,'屈指'),(27,'眨眼'),(29,'Flash'),(44,'犹豫'),(49,'抿嘴 · 右'),(54,'摇头 · 左'),(60,'摇头 · 右'),(65,'摇头 · 左'),(70,'收回目光'),(82,'眨眼 '),(89,'Pro'),(98,'会意'),(102,'露齿笑'),(110,'微笑保持')]:
    sc.timeline_markers.new(title,frame=n+1)
cam=old.camera.copy()
cam.data=cam.data.copy()
controls.objects.link(cam)
cam.name='Lens  |  Think'
sc.camera=cam
cam.data.type='ORTHO'
cam.rotation_euler=(pi/2,0,0)
cam.data.passepartout_alpha=1.
cam.location=W(((640.-cx)/px,-2010.,-211.2))
cam.data.ortho_scale=1310./px*SCALE

def daylight():
    x,z=np.meshgrid(np.linspace(-720,720,251),np.linspace(-210,650,175))
    g=np.exp(-.65*((x/252.)**2+((z-219.)/233.)**2))
    rgb=np.array([186.,184.,184.])+g[...,None]*[45.,39.,31.]
    back=surface('Light  |  Pearl grey',W(np.stack((x,x*0+420,-z),axis=-1)),rgb,controls,bpy.data.materials['01   Face & neck'])
    back.hide_select=True
    back.visible_shadow=False
daylight()

# Lettering in the scene, behind the actor. The front and shadow share
# one handle so the two pop animations can be retimed independently.
captions=collection('06  |  选项字卡')
def title(word,width,height,poses):
    art=bpy.data.images.load(str(base/'src'/(word+'.png')))
    art.pack()
    art.filepath='//src/'+word+'.png'
    holder=control('字卡  |  '+word,(0,0,0))
    for shadow in [True,False]:
        tag=word+(' · 投影' if shadow else ' · 字面')
        m=bpy.data.materials.new(tag)
        m.use_nodes=True
        tree=m.node_tree
        tree.nodes.clear()
        def add(kind,x,y):
            node=tree.nodes.new(kind)
            node.location=x,y
            return node
        link=tree.links.new
        tex=add('ShaderNodeTexImage',-800,0)
        tex.image=art
        tex.extension='CLIP'
        em=add('ShaderNodeEmission',-340,-100)
        mix=add('ShaderNodeMixShader',-95,50)
        trans=add('ShaderNodeBsdfTransparent',-340,80)
        out=add('ShaderNodeOutputMaterial',130,50)
        alpha=add('ShaderNodeMath',-504,240)
        alpha.operation='MULTIPLY'
        alpha.inputs[1].default_value=.18 if shadow else 1.
        link(tex.outputs['Alpha'],alpha.inputs[0])
        link(alpha.outputs[0],mix.inputs[0])
        link(trans.outputs[0],mix.inputs[1])
        link(em.outputs[0],mix.inputs[2])
        link(mix.outputs[0],out.inputs[0])
        if shadow:em.inputs[0].default_value=(.018,.033,.082,1.)
        else:link(tex.outputs[0],em.inputs[0])
        w,h=width*.5*SCALE/px,height*.5*SCALE/px
        mesh=bpy.data.meshes.new(tag)
        mesh.from_pydata([(-w,0,-h),(w,0,-h),(w,0,h),(-w,0,h)],[],[(0,1,2,3)])
        uv=mesh.uv_layers.new()
        for i,pair in enumerate([(0,0),(1,0),(1,1),(0,1)]):uv.data[i].uv=pair
        ob=bpy.data.objects.new(tag,mesh)
        captions.objects.link(ob)
        ob.parent=holder
        ob.location=(.0008,.004,-.005) if shadow else (0.,0.,0.)
        ob.data.materials.append(m)
        ob.visible_shadow=False
    for n,x,y,size,angle in poses:
        holder.location=W(((x+(13 if word=="Pro" else -6)-cx)/px,240.,(cy-y)/px))
        holder.scale=(size,)*3
        holder.rotation_euler=(0.,radians(angle),0.)
        for key in ('location','scale','rotation_euler'):
            holder.keyframe_insert(data_path=key,frame=n+1)
    holder.animation_data.action.name=word+' | 出场与回弹'
title('Flash',260.,96.,[(28,299,246,0.,-1.),(29,300,246,.55,-2.8),(30,300,245,.91,-3.4),
    (32,300,241,1.147,-3.6),(36,299,243,.994,-3.2),(41,299,244,1.,-3.2),(63,299,244,1.,-3.2),
    (64,302,245,.974,-2.),(65,309,251,.812,-.8),(66,314,257,.567,1.),(67,321,265,.18,2.),(68,324,269,0.,2.)])
title('Pro',187.,97.,[(88,918,255,0.,1.),(89,920,253,.47,2.7),(90,922,251,.83,3.2),
    (92,923,248,1.16,3.4),(96,923,249,1.002,3.),(97,923,249,.99,3.),(101,923,249,1.,3.),(120,923,249,1.,3.)])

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
        sp.shading.type='MATERIAL'
        sp.shading.use_scene_world=True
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
    sc.render.resolution_percentage=75
    sc.cycles.samples=10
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
    track=sc.sequence_editor_create().sequences.new_sound('HappyWan | 原声',str(audio),1,1)
    track.sound.pack()
    track.sound.filepath='//src/Reference.wav'
    sc.render.use_sequencer=True
    sc.frame_set(36)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
