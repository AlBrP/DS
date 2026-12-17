"""Run in Blender 4.3.2 with DS_Girl_FaceSizeHands.blend in background and -- save."""
import sys, runpy
from pathlib import Path
import bpy
import numpy as np

folder = Path(__file__).resolve().parents[1]
source = folder.parent/'FaceSizeHands'/'DS_Girl_FaceSizeHands.blend'
target = folder/'DS_Girl_FaceSizeHem.blend'
scale = np.array([.0018, .0018, -.0018])
origin = np.array([0.,840.,957.])

def smooth(x):
    x=np.clip(x,0.,1.)
    return x*x*(3.-2.*x)

def coordinates(data):
    a=np.empty((len(data),3),'f')
    data.foreach_get('co',a.ravel())
    return a

def adjust(ob, data):
    a=coordinates(data)
    xyz=(a+ob.location[:])/scale+origin
    use=xyz[:,2]>794.
    if use.any():
        q=xyz[use]
        x,y,h=q.T
        along=smooth((h-794.)/53.)
        spread=smooth((h-804.)/54.)
        # Lengthen above the stitching. Preserve the cuff depth and the original folds.
        toe=np.clip((853.-y)/24.,-1.,1.)
        x+=(x-42.*np.sign(x))*(.082*spread+.046*smooth((h-841.)/14.))
        y+=((y-853.)*.094-1.3)*spread
        h+=21.3*along-2.65*toe*spread
        if 'seam' in ob.name:
            h-=2.75*smooth((h-860.)/17.)
        a[use]=(q-origin)*scale-ob.location[:]
    # Keep the existing high rise under the longer knit band. Only ease
    # the depth and width where the shirt and waistband overlap.
    use=xyz[:,2]<493.
    if use.any():
        q=xyz[use]
        x,y,h=q.T
        back=smooth((y-820.)/25.)
        squeeze=(1.-smooth((h-471.)/24.))
        edge=smooth((np.abs(x)-14.)/42.)
        x*=1.-squeeze*(.025+.054*(1.-smooth((h-460.)/14.)))
        y-=squeeze*((y-832.)*(.019+edge*.155)+1.3+back*1.25)
        a[use]=(q-origin)*scale-ob.location[:]
    data.foreach_set('co',a.ravel())

def open_cuff(ob):
    # Remove the end caps across the trouser openings, keeping every side quad.
    import bmesh
    me=ob.data
    band=ob.name.startswith('Denim | stitched hem')
    count=104 if band else 108
    bm=bmesh.new()
    bm.from_mesh(me)
    end=len(bm.verts)-count
    caps=[f for f in bm.faces if all(v.index>=end for v in f.verts)
          or (band and all(v.index<count for v in f.verts))]
    assert len(caps)==(count//2-1)*(2 if band else 1)
    bmesh.ops.delete(bm,geom=caps,context='FACES')
    assert len(bm.verts)==len(me.vertices)
    bm.to_mesh(me)
    bm.free()


def dye(ob):
    # Match the measured tones of the dark denim at each height while
    # preserving the original wash, grain, pocket stitching and shadows.
    attr=ob.data.color_attributes['Pigment'].data
    rgba=np.empty((len(attr),4),'f')
    attr.foreach_get('color_srgb',rgba.ravel())
    rgb=rgba[:,:3].astype(float)*255
    if ob.name.startswith('Pocket'):
        color=np.array([76.,78.,89.])
    elif 'seam' in ob.name:
        color=np.array([41.,49.,66.])
    else:
        h=957.-(coordinates(ob.data.vertices)[:,2]+ob.location.z)/.0018
        stops=[445,470,493,517,553,608,648,682,710,757,798,827,844,856]
        base=np.interp(h,stops,[128,133,141,145,147,145,144,140,142,134,130,132,138,147])
        mid=np.interp(h,stops,[66,68,70,69,70,71,70,68,66,60,57,58,60,62])
        grain=rgb[:,1]-base
        cast=rgb-rgb[:,1:2]
        cast+=np.array([12.,0.,-14.])
        shadow=mid+grain*.91
        color=shadow[:,None]+np.array([-11.,0.,17.4])+.44*cast
        color[:,2]+=2.*smooth((h-700.)/95.)
    rgba[:,:3]=np.clip(color,15.,123.)/255.
    attr.foreach_set('color_srgb',rgba.ravel())

def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    # Reapply only the sweater and shirttail from the approved longer top.
    runpy.run_path(str(folder.parent/'FaceSizeDenim'/'src'/'build.py'))['sweater']()
    col=bpy.data.collections['10   Jeans | washed blue']
    for ob in col.objects:
        dye(ob)
        if ob.name.startswith("Pocket"):
            # Keep stitches fitted to the waistband at both ends of the limb slider.
            keys=ob.data.shape_keys.key_blocks
            thread=coordinates(keys[-1].data).ravel()
            keys[0].data.foreach_set("co",thread)
            ob.data.vertices.foreach_set("co",thread)
        adjust(ob,ob.data.vertices)
        if ob.data.shape_keys:
            for key in ob.data.shape_keys.key_blocks:
                adjust(ob,key.data)
        if ob.name.startswith(('Denim | tapered leg','Denim | stitched hem')):
            open_cuff(ob)
        ob.data.update()
    col.name='10   Jeans | dark wash'
    bpy.data.objects['Sweater | soft folds'].id_properties_ui('四肢轮廓').update(description='调整四肢轮廓，保留连体手掌、深色牛仔布和略加长的微喇裤脚。')
    bpy.context.view_layer.update()
    if '--' not in sys.argv or 'save' not in sys.argv:return
    if target.exists():raise FileExistsError(target)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)

if __name__=='__main__':build()
