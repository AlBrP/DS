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
target = base / "DS_Girl_FaceStudy.blend"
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

for file, group, name, outline, rows, columns, loop in parts:
    if group not in groups:
        continue
    with np.load(cache / file) as data:
        vertices, faces, colors = data["p"], data["f"], data["c"]
    mesh = bpy.data.meshes.new(name)
    origin = (vertices.min(axis=0) + vertices.max(axis=0)) * 0.5
    mesh.vertices.add(len(vertices))
    mesh.vertices.foreach_set("co", (vertices - origin).ravel())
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

# Preserve the four existing scenes. Save the study with its own output paths.
model = bpy.data.scenes["DS  01  |  Model"]
bpy.context.window.scene = model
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
    region.view_rotation = Euler((math.pi/2, 0, math.radians(-55)), 'XYZ').to_quaternion()
    region.view_location = Vector((0, -.043, 1.433))
    region.view_distance = .27 * max(1, area.width / max(1, area.height))
    space.overlay.show_overlays = False
    space.shading.type = 'SOLID'
    space.shading.light = 'FLAT'
    space.shading.color_type = 'VERTEX'
    space.clip_start = .001

assert len(bpy.data.scenes) == 4
assert sum(len(c.objects) for c in groups.values()) == len(parts)
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
    filepath=str(target), compress=True, relative_remap=False, copy=True
)
print('Face study saved', target)
