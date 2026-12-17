"""Run with Blender 4.3.2 -b FaceSize/DS_Girl_FaceSize.blend -P FaceMix/src/build.py.
Transfer the original chin rings into FaceRound and retain its current chin as a blend option.
"""
from pathlib import Path

import bpy
import numpy as np

folder = Path(__file__).resolve().parents[1]
size_path = folder.parent / 'FaceSize' / 'DS_Girl_FaceSize.blend'
round_path = folder.parent / 'FaceRound' / 'DS_Girl_FaceRound.blend'
target = folder / 'DS_Girl_FaceMix.blend'
head_name = 'Head | cheek planes & nose'
switch = '下巴切换 · 0 FaceSize · 1 FaceRound'
unit = .0018 * .233


def read(data):
    xyz = np.empty((len(data), 3), dtype=np.float32)
    data.foreach_get('co', xyz.ravel())
    return xyz.astype(float)


def topology(mesh):
    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', loops)
    return loops


def ease(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def chin_mask(world):
    # Drawing units. Match the whole lower chin, including its back and tip.
    # The side planes need a longer depth falloff than the front view does.
    x = np.abs(world[:,0]/unit)
    h = 766 + (742*.0018-world[:,2])/unit
    width = ease((h-691.)/23.)
    side = ease((x-23.)/37.)
    top = 692.-18.*side
    bottom = 712.+6.*side
    depth = ease((h-top)/(bottom-top))
    return np.stack((width, depth, width), axis=1)


def evaluated(ob):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    return read(ob.evaluated_get(dg).data.vertices)


def build():
    if target.exists():
        raise FileExistsError(target)
    assert bpy.app.background and Path(bpy.data.filepath).samefile(size_path)
    donor = bpy.data.objects[head_name]
    face_size = evaluated(donor)
    faces = topology(donor.data)
    transform = np.array(donor.matrix_world)
    common = {k.name:(read(k.data),k.value) for k in donor.data.shape_keys.key_blocks}

    bpy.ops.wm.open_mainfile(filepath=str(round_path), load_ui=True, use_scripts=False)
    head = bpy.data.objects[head_name]
    face_round = evaluated(head)
    assert np.array_equal(transform, np.array(head.matrix_world))
    assert face_round.shape==face_size.shape==(340*320,3)
    assert np.array_equal(faces,topology(head.data))
    keys = head.data.shape_keys
    blocks = keys.key_blocks
    assert keys.use_relative
    for key,(coords,val) in common.items():
        assert np.array_equal(read(blocks[key].data),coords) and blocks[key].value==val
    basis = read(keys.reference_key.data)
    w = chin_mask(face_size + np.array(head.location))
    updates = ['转面 · 颊线与下巴','转面 · 鼻尖与唇线','转面 · 眼弧与遮挡','下巴圆润度']
    assert set(blocks.keys()) == set(common).union(updates)
    for label in updates:
        k = blocks[label]
        assert k.relative_key==keys.reference_key and not k.mute
    assert all(blocks[n].value == 1. for n in updates[:3])
    # Split the existing head deltas at the seam. Keep the FaceRound cheek
    # correction, including the small part of its last slider above the chin.
    original = {n:read(blocks[n].data)-basis for n in updates}
    jaw,nose,eyes,rounding = updates
    original[jaw] += blocks[rounding].value*original[rounding]
    assert not np.any(original[eyes]*w)
    for n in (jaw,nose):
        data = basis + (1.-w)*original[n]
        blocks[n].data.foreach_set('co', data.astype('f').ravel())

    # Reuse the independent roundness key so only one slider controls the chin.
    # Zero leaves the FaceSize vertices untouched. One recovers FaceRound.
    knob = blocks[rounding]
    knob.name = switch
    knob.slider_max = 1.
    knob.value = 0.
    data = basis + w*(original[jaw]+original[nose])
    knob.data.foreach_set('co', data.astype('f').ravel())
    head.active_shape_key_index = blocks.find(switch)
    bpy.context.view_layer.objects.active = head
    head.select_set(True)
    for t in (1.,.5,0.):
        knob.value = t
        expected = face_round + (1.-t)*w*(face_size-face_round)
        result = evaluated(head)
        error = np.abs(result-expected).max()
        print('Switch',t,'max coordinate error',error,flush=True)
        assert error<1e-7
    assert np.array_equal(result[(w==1).all(1)],face_size[(w==1).all(1)])
    assert len(bpy.data.scenes)==4 and bpy.context.scene.name=='DS  01  |  Model'
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
        filepath=str(target),compress=True,relative_remap=False,copy=True)


if __name__ == '__main__':
    build()
