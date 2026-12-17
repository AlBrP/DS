"""Add a reversible, local chin correction to the saved FaceVideo model in Blender 4.3.2."""
import sys
from pathlib import Path
import numpy as np

base = Path(__file__).resolve().parents[1]
source = base.parent / 'FaceVideo' / 'DS_Girl_FaceVideo.blend'
target = base / 'DS_Girl_FaceRound.blend'
name = '下巴圆润度'
unit = .0018*.233
origin = np.array([0.,-1210*unit,742*.0018+766*unit])
axes = np.array([unit,unit,-unit])


def ease(t):
    t = np.clip(t,0.,1.)
    return t*t*(3.-2.*t)


def round_chin(rings):
    """Work in the source portrait space with height increasing downwards."""
    h = rings[:,0:1,2]
    end = h[-1,0]
    theta = np.arange(320)[None,:]*np.pi/160.
    sin,cos = np.sin(theta),np.cos(theta)
    lift = 5.0
    new_h = h-lift*ease((h-710)/(end-710))
    d = np.clip(end-lift-new_h,0.,65.)
    # End the jaw in a broad, tangent arc with a gentle transition to the cheeks.
    radius = np.sqrt(.18+183*d+1.96*d*d-.00025*d**4)
    blend = ease((63.-d)/34.)
    out = rings.copy()
    out[:,:,0] += blend*(radius*sin-rings[:,:,0])
    # Give the front half of each ring some volume in three-quarter views.
    # Near the tip both halves converge on one smooth, closed oval.
    roll = ease((h-695)/31.)*ease(d/29.)
    out[:,:,1] -= roll*(1.5+6.0*(4.*cos*cos*sin*sin)*ease(cos/.5))
    fore = 1052.6-np.sqrt(.25+94*d)+1.18*d-.019*d*d
    rear = 1052.6+np.sqrt(.25+132*d)+3.18*d
    cap = fore+(rear-fore)*(.5-.5*cos)
    out[:,:,1] += (cap-out[:,:,1])*ease((21.-d)/17.)
    out[:,:,2] = new_h
    # Blend the lower rings along their tangent to avoid a kink where the
    # lower oval becomes a wide, flatter section under the mouth.
    for _ in range(4):
        avg = (out[:-2,:,:2]+out[2:,:,:2])*.5
        w = (ease((h[1:-1]-699.)/20.)*ease((end-h[1:-1]-3.)/10.))[:,:,None]
        out[1:-1,:,:2] += .66*w*(avg-out[1:-1,:,:2])
    out[h[:,0]<695.] = rings[h[:,0]<695.]
    return out


def coords(block):
    a=np.empty((len(block.data),3),dtype='f')
    block.data.foreach_get('co',a.ravel())
    return a.astype(float)


def build():
    import bpy
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    bpy.context.view_layer.update()
    head = bpy.data.objects['Head | cheek planes & nose']
    keys = head.data.shape_keys
    assert keys.use_relative and name not in keys.key_blocks
    basis = coords(keys.reference_key)
    mixed = basis.copy()
    for k in list(keys.key_blocks)[1:]:
        assert k.relative_key==keys.reference_key and not k.mute and k.value==1.
        mixed += coords(k)-basis
    rings = ((mixed+np.asarray(head.location)-origin)/axes).reshape(340,320,3)
    delta = round_chin(rings)-rings
    assert np.isfinite(delta).all() and not np.any(delta[rings[:,:,2]<695.])
    k = head.shape_key_add(name=name,from_mix=False)
    k.data.foreach_set('co',(basis+delta.reshape(-1,3)*axes).astype('f').ravel())
    k.slider_max = 1.3
    k.value = .8
    head.active_shape_key_index = keys.key_blocks.find(name)
    bpy.context.view_layer.objects.active = head
    head.select_set(True)
    bpy.context.view_layer.update()
    if '--' in sys.argv and 'preview' in sys.argv:
        return
    if target.exists():
        raise FileExistsError(target)
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,
                                                   relative_remap=False,copy=True)


if __name__=='__main__':
    build()
