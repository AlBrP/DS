import bpy,math,json,numpy as np
from pathlib import Path
from mathutils import Vector
base=folder.parent/'DS'
files=base/'cache'
assert bpy.app.version[:3]==(4,3,2)
assert (not bpy.data.filepath and not bpy.data.is_dirty and set(bpy.data.objects.keys())=={'Cube','Camera','Light'}) or all(s.get('ds_build') for s in bpy.data.scenes)
old=list(bpy.data.scenes)
def scene(label):
    sc=bpy.data.scenes.new(label);sc['ds_build']=True;return sc
model=scene('DS  01  |  Model');bpy.context.window.scene=model
for sc in old:bpy.data.scenes.remove(sc)
bpy.data.orphans_purge(do_recursive=True);model.name='DS  01  |  Model'
portrait=scene('DS  02  |  Portrait');sheet=scene('DS  03  |  Turnaround')
def obj(name,data,parent):
    ob=bpy.data.objects.new(name,data);parent.objects.link(ob);return ob
def collection(name,parent=None):
    c=bpy.data.collections.new(name)
    if parent:parent.children.link(c)
    return c
px=.0018
def setup(sc,x,h,width,height,ortho,background,azimuth=0):
    world=bpy.data.worlds.new(sc.name);world.use_nodes=True
    next(n for n in world.node_tree.nodes if n.type=='BACKGROUND').inputs[0].default_value=(*[((k/255+.055)/1.055)**2.4 for k in background],1)
    sc.world=world;sc.render.engine='CYCLES';sc.cycles.samples=5;sc.cycles.preview_samples=4;sc.cycles.use_denoising=False;sc.cycles.max_bounces=0;sc.cycles.transparent_max_bounces=32;sc.cycles.filter_width=1.33
    sc.render.resolution_x=width;sc.render.resolution_y=height;sc.render.resolution_percentage=100;sc.render.image_settings.color_mode='RGB';sc.view_settings.view_transform='Standard'
    data=bpy.data.cameras.new(sc.name);data.type='ORTHO';data.ortho_scale=ortho*px;data.passepartout_alpha=1
    cam=obj('Lens  |  '+sc.name,data,sc.collection);cam.location=((x+4000*math.sin(azimuth))*px,-4000*math.cos(azimuth)*px,(957-h)*px);cam.rotation_euler=(math.pi/2,0,azimuth);sc.camera=cam
    sc.render.filepath=str(base/(sc.name.split()[-1]+'.png'))
setup(model,0,498,1440,2048,1008,(240,239,237),.24)
setup(portrait,1176,496,2352,992,2352,(214,211,209))
setup(sheet,1176,496,2352,992,2352,(233,228,224))
root=collection('DS  |  Character',model.collection);groups={}
def material(name,outline=False):
    mat=bpy.data.materials.new(name);mat.use_nodes=True;nt=mat.node_tree;n=nt.nodes;link=nt.links.new;n.clear();emit=n.new('ShaderNodeEmission');emit.location=(0,160);out=n.new('ShaderNodeOutputMaterial');out.location=(460,100)
    if outline:
        emit.inputs[0].default_value=(.024,.021,.036,1);tr=n.new('ShaderNodeBsdfTransparent');tr.location=(0,-50);geom=n.new('ShaderNodeNewGeometry');geom.location=(-230,260);mix=n.new('ShaderNodeMixShader');mix.location=(245,70);link(geom.outputs['Backfacing'],mix.inputs[0]);link(emit.outputs[0],mix.inputs[1]);link(tr.outputs[0],mix.inputs[2]);link(mix.outputs[0],out.inputs[0]);mat.use_backface_culling=True
    else:
        vc=n.new('ShaderNodeVertexColor');vc.layer_name='Pigment';vc.location=(-300,160);link(vc.outputs[0],emit.inputs[0]);link(emit.outputs[0],out.inputs[0])
    return mat
ink=material('DS | soft ink',True);mats={}
for file,group,name,outline,m,n,loop in json.loads((files/'parts.json').read_text()):
    if group not in groups:
        groups[group]=collection(group,root if not group.startswith('12') else None);mats[group]=material(group)
    with np.load(files/file) as data:
        p=data['p'];f=data['f'];c=data['c'];me=bpy.data.meshes.new(name)
        origin=(p.min(axis=0)+p.max(axis=0))*.5
        me.vertices.add(len(p));me.vertices.foreach_set('co',(p-origin).ravel());me.loops.add(f.size);me.loops.foreach_set('vertex_index',f.ravel());me.polygons.add(len(f));me.polygons.foreach_set('loop_start',np.arange(0,f.size,4,dtype='i'));me.polygons.foreach_set('use_smooth',np.ones(len(f),dtype=bool));me.update(calc_edges=True)
        attr=me.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT');attr.data.foreach_set('color_srgb',(np.column_stack((c,np.full(len(p),255)))/255).astype('f').ravel());me.color_attributes.active_color=attr
        ob=obj(name,me,groups[group]);ob.location=origin;me.materials.append(mats[group]);ob.color=(*((c.mean(axis=0)/255)**2.2),1)
        if outline:
            me.materials.append(ink);mod=ob.modifiers.new('Ink | silhouette','SOLIDIFY');mod.thickness=outline*px*(1.19 if int(group[:2])>=6 else 1);mod.use_rim=False;mod.offset=1;mod.use_flip_normals=True;mod.material_offset=1;mod.show_viewport=False
def place(sc,label,coll,x,h,deg,scale=1):
    ob=obj(label,None,sc.collection);ob.instance_type='COLLECTION';ob.instance_collection=coll;ob.location=(x*px,0,(957-h)*px);ob.rotation_euler.z=math.radians(deg);ob.scale=(scale,)*3;ob.empty_display_size=.02;return ob
body=collection('DS | linked wardrobe');bust=collection('DS | linked portrait')
for key,part in groups.items():
    if key.startswith('12'):
        place(sheet,'Tail | separate accessory',part,1960,957,0)
        detail=scene('DS  04  |  Flukes');setup(detail,-5,538,1600,1280,718,(233,228,224));detail.collection.children.link(part);continue
    body.children.link(part)
    if int(key[:2])<=7:bust.children.link(part)
for label,x,y,angle,xx,yy in [('Front',374,957,0,460,766),('Profile',840,957,-90,1210,759),('Back',1302,957,180,1924,770)]:
    place(sheet,label,body,x,y,angle);place(portrait,'Detail | '+label,bust,xx,yy+(957-215)/.233,angle,1/.233)
for sc,file in [(portrait,'portrait'),(sheet,'turnaround')]:
    ref=bpy.data.images.load(str(base/'ref'/(file+'.png')));ref.name='Reference | '+file;ref.pack();ref.filepath='//ref/'+file+'.png';slot=sc.camera.data.background_images.new();slot.image=ref;slot.alpha=.45;slot.display_depth='FRONT';sc.camera.data.show_background_images=False
ref=bpy.data.images.load(str(base/'ref'/'sneakers.png'));ref.name='Reference | canvas';ref.pack();ref.use_fake_user=True;ref.filepath='//ref/sneakers.png'
def show(sc):
    bpy.context.window.scene=sc
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                sp=area.spaces.active;sp.shading.type='SOLID';sp.shading.light='FLAT';sp.shading.color_type='VERTEX';sp.shading.show_cavity=False;sp.shading.show_shadows=False;sp.overlay.show_overlays=False;sp.shading.background_type='VIEWPORT';sp.shading.background_color=(.74,.72,.71);sp.camera=sc.camera;sp.region_3d.view_perspective='CAMERA';sp.region_3d.view_camera_zoom=10;sp.region_3d.view_distance=2
show(portrait)
print('Built',len(root.all_objects),sum(len(ob.data.polygons) for ob in root.all_objects))
def proof(sc,percent=70):
    sc.render.resolution_percentage=percent;sc.cycles.samples=3;bpy.ops.render.render(write_still=True,scene=sc.name);sc.render.resolution_percentage=100
