"""Add a reversible eye-width adjustment to the saved EyeStudy model."""
from pathlib import Path
import math

import bpy
import numpy as np
from mathutils import Euler, Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / 'EyeStudy' / 'DS_Girl_EyeStudy.blend'
target = base / 'DS_Girl_EyeWidth.blend'
key_name = '眼尾内收'
head = bpy.data.objects['Head | cheek planes & nose']
unit = .0018 * .233


def ease(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def add_width_key(ob):
    # Express the local basis in the reference portrait coordinates.
    basis = (ob.data.shape_keys.reference_key if ob.data.shape_keys else
             ob.shape_key_add(name='Basis', from_mix=False))
    co = np.empty((len(basis.data), 3), dtype='f')
    basis.data.foreach_get('co', co.ravel())
    x, y, h = ((co + np.asarray(ob.location)) / unit).T
    y = 1210 + y
    h = 766 + (742 / .233) - h
    r = np.abs(x)
    # Compress the outer sclera and taper the lash tips a little more.
    # The iris and inner canthus remain fixed. Preserve profile depth.
    offset = 7.5*ease((r-142)/36) + 2.5*ease((r-175)/14)
    if ob == head:
        # Fade out over the temple to preserve the face silhouette.
        offset *= ease((196-r)/19)
    offset *= ease((h-463)/38)*ease((599-h)/33)*ease((1198-y)/56)
    if np.max(offset) < .001:
        return
    co[:,0] -= np.sign(x)*offset*unit
    key = ob.shape_key_add(name=key_name, from_mix=False)
    key.data.foreach_set('co', co.ravel())
    key.slider_max = 1.5
    key.value = 1.
    if ob == head:
        ob.active_shape_key_index = len(ob.data.shape_keys.key_blocks)-1
    else:
        driver = key.driver_add('value').driver
        driver.type = 'AVERAGE'
        var = driver.variables.new()
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'KEY'
        var.targets[0].id = head.data.shape_keys
        var.targets[0].data_path = head.data.shape_keys.key_blocks[key_name].path_from_id('value')


def apply():
    assert head.data.shape_keys.key_blocks.get(key_name) is None
    add_width_key(head)
    for ob in bpy.data.collections['02   Eyes & expression'].objects:
        if ob.name.startswith(('Eye |', 'Lid fold', 'Upper lashes', 'Lower lashes',
                               'Silk lash', 'Wing', 'Lash flick')):
            add_width_key(ob)
    bpy.context.view_layer.update()


def save():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    if target.exists():
        raise FileExistsError(target)
    apply()
    # Match the approximate angle of the three-quarter viewport reference.
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            reg = area.spaces.active.region_3d
            reg.view_rotation = Euler((math.radians(91), 0, math.radians(30)), 'XYZ').to_quaternion()
            reg.view_location = Vector((0, -.035, 1.445))
            reg.view_perspective = 'PERSP'
            reg.view_distance = 1.03
            area.spaces.active.lens = 50
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
        filepath=str(target), compress=True, copy=True, relative_remap=False)
    print("Saved", target)


if __name__ == '__main__':
    save()
