"""Replace the generated head while retaining the existing scenes and wardrobe."""

import json
from pathlib import Path

import bpy
import numpy as np

base = Path(__file__).resolve().parents[1]
parts = json.loads((base / "cache" / "parts.json").read_text())
assert all(scene.get("ds_build") for scene in bpy.data.scenes)
assert bpy.app.version[:3] == (4, 3, 2)
groups = {
    collection.name: collection
    for collection in bpy.data.collections
    if collection.name[:2] in {"01", "02", "03", "04", "05"}
}
for collection in groups.values():
    for ob in list(collection.objects):
        mesh = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)

for file, group, name, outline, rows, columns, loop in parts:
    if group not in groups:
        continue
    with np.load(base / "cache" / file) as data:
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

portrait = bpy.data.scenes["DS  02  |  Portrait"]
bpy.context.window.scene = portrait
portrait.render.resolution_percentage = 80
portrait.cycles.samples = 8
portrait.render.filepath = str(base / "cache" / "Head_Proof.png")
bpy.ops.render.render(write_still=True, scene=portrait.name)
portrait.render.resolution_percentage = 100
portrait.cycles.samples = 16
portrait.render.filepath = "//Portrait.png"
print("Updated head meshes and rendered", base / "cache" / "Head_Proof.png")
