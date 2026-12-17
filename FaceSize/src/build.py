"""Apply a reversible front-view contour correction to the EyeStudy model.

Run in Blender 4.3.2 in background mode with DS_Girl_EyeStudy.blend open.
The input file, the four cameras and the previous profile control stay intact.
"""

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector


base = Path(__file__).resolve().parents[1]
source = base.parent / 'EyeStudy' / 'DS_Girl_EyeStudy.blend'
target = base / 'DS_Girl_FaceSize.blend'
key_name = '脸颊与下颌收窄'
head = bpy.data.objects['Head | cheek planes & nose']
unit = .0018 * .233


def ease(t):
    t = np.clip(t, 0., 1.)
    return t*t*(3.-2.*t)


def contour(x, h):
    """Horizontal displacements in the coordinate system of ref/portrait.png."""
    # The difference is largest below the blushing area. Ease into the
    # smaller width under the lower lids and roll back out around the chin.
    reduction = .032 * ease((h-504)/83)
    reduction += .040 * np.exp(-((h-654)/44)**2) * ease((h-505)/70)
    reduction *= ease((737-h)/23)
    # Keep the slightly rounded end of the drawn chin at its original height.
    reduction -= .115 * ease((h-721)/29)
    # Leave the irises and central features in place. Fit the outer canthi,
    # lashes and blush to the skin using the same continuous displacement.
    lower = ease((h-584)/49)
    mask = ease((np.abs(x)-140)/(188-140))
    mask += (ease((np.abs(x)-24)/92) - mask) * lower
    mask += (1-mask) * ease((h-689)/38)
    return -x * reduction * mask


def fit(ob):
    mesh = ob.data
    data = mesh.shape_keys.reference_key.data if mesh.shape_keys else mesh.vertices
    coords = np.empty((len(data), 3), dtype='f')
    data.foreach_get('co', coords.ravel())
    x, _, z = ((coords + np.asarray(ob.location))/unit).T
    h = 766 + 742/.233 - z
    if ob.name.startswith('Clip'):
        # Hide the newly exposed tip of the backing lock under the side
        # fringe. The barrette, root and outer silhouette do not move.
        coords[:, 2] += 15 * ease((h-585)/71) * unit
    else:
        dx = contour(x, h)
        if ob == head:
            # Blend the last few rings into a rounded cap, still centered
            # on the original chin tip. Preserve the side-view profile.
            assert x.size == 340 * 320
            rings = x.reshape(340, 320)
            radius = np.repeat(np.max(rings, axis=1), rings.shape[1])
            d = np.maximum(763-h, 0.)
            cap = np.sqrt(.25 + d*(75 + 3.6*d))
            dx += (x*cap/radius - x - dx) * ease((h-750)/11)
        if np.max(np.abs(dx)) < .001:
            return
        coords[:, 0] += dx*unit
    if not mesh.shape_keys:
        ob.shape_key_add(name='Basis', from_mix=False)
    key = ob.shape_key_add(name=key_name, from_mix=False)
    key.data.foreach_set('co', coords.ravel())
    key.slider_max = 1.35
    key.value = 1.
    if ob == head:
        ob.active_shape_key_index = len(mesh.shape_keys.key_blocks)-1
    else:
        driver = key.driver_add('value').driver
        driver.type = 'AVERAGE'
        var = driver.variables.new()
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'KEY'
        var.targets[0].id = head.data.shape_keys
        var.targets[0].data_path = head.active_shape_key.path_from_id('value')


def apply():
    assert key_name not in head.data.shape_keys.key_blocks
    fit(head)
    for ob in bpy.data.collections['02   Eyes & expression'].objects:
        fit(ob)
    for ob in bpy.data.collections['03   Hair | ocean bob'].objects:
        if ob.name.startswith(('Clip | backing lock', 'Clip seam | backing lock')):
            fit(ob)
    bpy.context.view_layer.update()


def save():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    if target.exists():
        raise FileExistsError(target)
    apply()
    assert bpy.context.window.scene.name == 'DS  01  |  Model'
    bpy.context.view_layer.objects.active = head
    head.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            sp = area.spaces.active
            reg = sp.region_3d
            reg.view_rotation = Euler((math.pi/2, 0, 0), 'XYZ').to_quaternion()
            reg.view_location = Vector((0, -.043, 1.448))
            reg.view_perspective = 'ORTHO'
            reg.view_distance = .30 * max(1., area.width / max(1, area.height))
            sp.lens = 50
        elif area.type == 'PROPERTIES':
            area.spaces.active.context = 'DATA'
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
        filepath=str(target), compress=True, copy=True, relative_remap=False)
    print('Saved', target)


if __name__ == '__main__':
    save()
