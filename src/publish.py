import bpy
from pathlib import Path
base=folder.parent/'DS'
scenes=sorted(bpy.data.scenes,key=lambda sc:sc.name)
assert len(scenes)==4 and all(sc.get('ds_build') for sc in scenes)
model,portrait,sheet,detail=scenes
for image in list(bpy.data.images):
    if image.name.startswith('Reference | canvas.') and image.users==1 and image.use_fake_user:
        bpy.data.images.remove(image)
refs=[im for im in bpy.data.images if im.name.startswith('Reference |')]
assert len(refs)==3 and all(im.packed_file for im in refs)
for sc in scenes:
    sc.render.resolution_percentage=100;sc.cycles.samples=16;sc.cycles.use_adaptive_sampling=False
    sc.render.filepath=str(base/(sc.name.split()[-1]+'.png'))
    if sc!=detail:bpy.ops.render.render(write_still=True,scene=sc.name)
    sc.render.filepath='//'+sc.name.split()[-1]+'.png'
bpy.context.window.scene=model
for area in bpy.context.screen.areas:
    if area.type!='VIEW_3D':continue
    space=area.spaces.active;space.camera=model.camera;region=space.region_3d
    region.view_perspective='ORTHO';region.view_rotation=(.70710678,.70710678,0,0);region.view_location=(0,0,.825)
    region.view_distance=1.32*max(1,area.width/max(area.height,1))
    space.shading.background_type='VIEWPORT';space.shading.background_color=(.76,.743,.724)
    space.clip_start=.001
target=base/'DS_Girl.blend'
assert not target.exists()
print(bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False))
with bpy.data.libraries.load(str(target),link=False) as (src,dst):
    print(src.scenes,len(src.meshes),len(src.materials),len(src.images),target.stat().st_size)
