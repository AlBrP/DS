"""Replace the generated head while retaining the existing scenes and wardrobe."""

import json
import sys
import math
from mathutils import Euler, Vector
from pathlib import Path

import bpy
import numpy as np

base = Path(__file__).resolve().parents[1]
source = base.parent / "DS_Girl.blend"
target = base / "DS_Girl_ThreeQuarter.blend"
assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
if target.exists():
    raise FileExistsError(target)
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
cache = Path(args[0]) if args else base / "cache"
parts = json.loads((cache / "parts.json").read_text())
assert all(scene.get("ds_build") for scene in bpy.data.scenes)
assert bpy.app.version[:3] == (4, 3, 2)
groups = {
    collection.name: collection
    for collection in bpy.data.collections
    if collection.name[:2] in {"01", "02", "03", "04", "05"}
}
assert len(groups) == 5 and set(groups) == {p[1] for p in parts}
assert all((cache / p[0]).is_file() for p in parts)
for collection in groups.values():
    for ob in list(collection.objects):
        mesh = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)

key_name = "下半脸内收"
head = None
for file, group, name, outline, rows, columns, loop in parts:
    if group not in groups:
        continue
    with np.load(cache / file) as data:
        vertices, faces, colors = data["p"], data["f"], data["c"]
        depth = data["depth"] if "depth" in data else None
    mesh = bpy.data.meshes.new(name)
    origin = (vertices.min(axis=0) + vertices.max(axis=0)) * 0.5
    mesh.vertices.add(len(vertices))
    local = vertices - origin
    if depth is not None:
        local[:,1] -= depth
    mesh.vertices.foreach_set("co", local.ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set(
        "loop_start", np.arange(0, faces.size, 4, dtype="i")
    )
    mesh.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    mesh.update(calc_edges=True)
    attribute = mesh.color_attributes.new(
        name="Pigment", type="BYTE_COLOR", domain="POINT"
    )
    rgba = np.column_stack((colors, np.full(len(vertices), 255))) / 255
    attribute.data.foreach_set("color_srgb", rgba.astype("f").ravel())
    mesh.color_attributes.active_color = attribute
    ob = bpy.data.objects.new(name, mesh)
    groups[group].objects.link(ob)
    ob.location = origin
    if depth is not None:
        ob.shape_key_add(name="Basis", from_mix=False)
        key = ob.shape_key_add(name=key_name, from_mix=False)
        key.data.foreach_set("co", (vertices-origin).ravel())
        key.slider_max = 1.25
        key.value = 1.0
        ob.active_shape_key_index = 1
        if name.startswith("Head |"):
            head = ob
        else:
            # One control drives the mouth, nose detail and blush strokes.
            # A built-in driver works with Blender script execution disabled.
            driver = key.driver_add("value").driver
            driver.type = 'AVERAGE'
            var = driver.variables.new()
            var.type = 'SINGLE_PROP'
            var.targets[0].id_type = 'KEY'
            var.targets[0].id = head.data.shape_keys
            var.targets[0].data_path = head.active_shape_key.path_from_id("value")
    mesh.materials.append(bpy.data.materials[group])
    ob.color = (*((colors.mean(axis=0) / 255) ** 2.2), 1)
    if outline:
        mesh.materials.append(bpy.data.materials["DS | soft ink"])
        modifier = ob.modifiers.new("Ink | silhouette", "SOLIDIFY")
        modifier.thickness = outline * 0.0018
        modifier.use_rim = False
        modifier.offset = 1
        modifier.use_flip_normals = True
        modifier.material_offset = 1
        modifier.show_viewport = False
        if name.startswith("Head |"):
            # Soften ink on the nasal bridge in 3/4 views. The centerline
            # stays inked for the outer silhouette in a full profile.
            x = np.abs(vertices[:, 0]) / (.0018 * .233)
            h = (742 - vertices[:,2] / .0018) / .233 + 766
            gate = np.clip((x-2)/10,0,1) * np.clip((77-x)/28,0,1)
            gate *= np.clip((h-490)/40,0,1) * np.clip((685-h)/41,0,1)
            ink = ob.vertex_groups.new(name="Nose | contour")
            steps = np.rint(32*(1-.975*gate)).astype(int)
            for k in np.unique(steps):
                ink.add(np.flatnonzero(steps==k).tolist(), float(k)/32, 'REPLACE')
            modifier.vertex_group = ink.name
            modifier.thickness_vertex_group = 0.0

# Preserve the four existing scenes. Save the study with its own output paths.
model = bpy.data.scenes["DS  01  |  Model"]
bpy.context.window.scene = model
assert head is not None
for selected in bpy.context.selected_objects:
    selected.select_set(False)
bpy.context.view_layer.objects.active = head
head.select_set(True)
for scene in bpy.data.scenes:
    scene.render.filepath = "//" + scene.name.split()[-1] + ".png"
for image in bpy.data.images:
    if image.name.startswith("Reference |"):
        assert image.packed_file
        source_path = Path(bpy.path.abspath(image.filepath))
        assert source_path.is_file()
        image.filepath = "//../ref/" + source_path.name
for area in bpy.context.screen.areas:
    if area.type != 'VIEW_3D':
        continue
    space = area.spaces.active
    region = space.region_3d
    region.view_perspective = 'ORTHO'
    region.view_rotation = Euler((math.pi/2, 0, math.radians(-38)), 'XYZ').to_quaternion()
    region.view_location = Vector((0, -.043, 1.433))
    region.view_distance = .27 * max(1, area.width / max(1, area.height))
    space.overlay.show_overlays = False
    space.shading.type = 'SOLID'
    space.shading.light = 'FLAT'
    space.shading.color_type = 'VERTEX'
    space.shading.show_object_outline = False
    space.clip_start = .001

assert len(bpy.data.scenes) == 4
assert sum(len(c.objects) for c in groups.values()) == len(parts)
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
    filepath=str(target), compress=True, relative_remap=False, copy=True
)
print('Face study saved', target)
