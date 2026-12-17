"""Blender 4.3.2, background, with ../FaceSize/DS_Girl_FaceSize.blend as input.
Rebuild in FaceVideo or use -- preview to inspect in memory without saving.
The three controls are relative to the untouched input. All distances in the
deformation functions use the original portrait drawing's coordinate system.
"""
from pathlib import Path
import sys
import math
import bpy
import numpy as np
from mathutils import Euler, Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / 'FaceSize' / 'DS_Girl_FaceSize.blend'
target = base / 'DS_Girl_FaceVideo.blend'
head = bpy.data.objects['Head | cheek planes & nose']
expression = bpy.data.collections['02   Eyes & expression']
unit = .0018 * .233
axes = np.array([unit, unit, -unit])
origin = np.array([0., -1210*unit, 742*.0018 + 766*unit])
JAW = '转面 · 颊线与下巴'
NOSE = '转面 · 鼻尖与唇线'
EYES = '转面 · 眼弧与遮挡'


def ease(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def g(x):
    return np.exp(-x*x)


def curve(x, knots):
    """Shape preserving cubic through the measured profile stations."""
    t, v = np.array(knots, dtype=float).T
    dt = np.diff(t)
    slopes = np.diff(v)/dt
    m = np.zeros_like(t)
    for k in range(1, len(t)-1):
        a, b = slopes[k-1:k+1]
        if a*b > 0.:
            l, r = dt[k-1:k+1]
            m[k] = 3*(l+r)/((2*r+l)/a + (r+2*l)/b)
    m[0], m[-1] = slopes[0], slopes[-1]
    i = np.clip(np.searchsorted(t,x)-1, 0, len(t)-2)
    u = np.clip((x-t[i])/dt[i], 0., 1.)
    return (v[i] + (v[i+1]-v[i])*ease(u) +
            u*(1-u)*dt[i]*((1-u)*m[i]-u*m[i+1]))


def coords(data):
    a = np.empty((len(data),3), dtype='f')
    data.foreach_get('co',a.ravel())
    return a.astype(float)


def read(ob):
    keys = ob.data.shape_keys
    if keys:
        basis = coords(keys.reference_key.data)
        mixed = basis.copy()
        for k in list(keys.key_blocks)[1:]:
            assert k.relative_key == keys.reference_key and not k.mute
            mixed += (coords(k.data)-basis)*k.value
    else:
        basis = mixed = coords(ob.data.vertices)
    assert not ob.parent and tuple(ob.scale) == (1.,1.,1.)
    return basis, (mixed + np.array(ob.location) - origin)/axes


def install(ob, basis, name, delta):
    if np.max(np.abs(delta)) < .025:
        return
    assert np.isfinite(delta).all()
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis', from_mix=False)
    key = ob.shape_key_add(name=name, from_mix=False)
    key.data.foreach_set('co', (basis + delta*axes).astype('f').ravel())
    key.slider_max = 1.
    key.value = 1.
    if ob != head:
        d = key.driver_add('value').driver
        d.type = 'AVERAGE'
        v = d.variables.new()
        v.type = 'SINGLE_PROP'
        t = v.targets[0]
        t.id_type = 'KEY'
        t.id = head.data.shape_keys
        t.data_path = t.id.key_blocks[name].path_from_id('value')


def jaw(p):
    """Set width and sagittal position separately, especially near the cap."""
    x,y,h = p.T
    d = np.zeros_like(p)
    r = np.clip(np.abs(x)/np.interp(h, heights, radii), 0., 1.)
    # Narrow the last part of the jaw while holding the cheekbones and height.
    narrow = curve(h, [(615,0),(650,.012),(680,.009),(701,.012),
                       (719,.028),(737,.055),(751,.103),(758,.135),(763,.135)])
    d[:,0] = -x*narrow*ease((h-615)/36)
    # Rotate the oblique plane into the chin. Both halves join at the
    # widest part of each horizontal ring. The tip is moved as a single cap.
    delay = curve(h, [(675,0),(687,.1),(698,1.6),(709,5.6),
                      (725,9.7),(741,11.2),(754,11.6),(763,8.2)])
    turn = curve(h, [(595,0),(631,1.4),(655,2.5),(672,4.6),(688,8.8),
                     (705,14.2),(722,17.6),(733,17.5),(746,14.1),
                     (754,9.5),(760,3.4),(763,0)])
    front = ease((np.interp(h,heights,side_y)-y)/60)
    edge = 4*r*r*(1-r*r)
    d[:,1] = delay + turn*(.48*edge*front+r*r*1.02)
    # Tame the outward swell just under the far lower lid.
    d[:,1] += 4.4*g((h-596)/27)*g((np.abs(x)-139)/34)*ease((1160-y)/40)
    # Smooth the lower tangent across the last cheek rings.
    d[:,1] -= 2.1*g((h-695)/22)*g((np.abs(x)-77)/38)*ease((1150-y)/46)
    return d


def chin(p, delta):
    """Concentrate the bottom rings around the tangent of the chin cap."""
    shaped = (p+delta).reshape(340,320,3)
    z = np.maximum(0.,763.-heights)
    d = z*(1.-.79*ease((16.-z)/16.))
    new_h = 763.-d
    i = np.clip(np.searchsorted(heights,new_h)-1,0,len(heights)-2)
    f = ((new_h-heights[i])/(heights[i+1]-heights[i]))[:,None,None]
    sampled = shaped[i]*(1.-f) + shaped[i+1]*f
    theta = np.arange(320)[None,:]*(2*np.pi/320)
    d = d[:,None]
    tip = np.empty_like(sampled)
    tip[:,:,0] = np.sqrt(.18+56*d+3.14*d*d)*np.sin(theta)
    fore = 1050.6-np.sqrt(.25+45*d)+.47*d
    rear = 1050.6+np.sqrt(.25+72*d)+3.62*d
    tip[:,:,1] = fore+(rear-fore)*(.5-.5*np.cos(theta))
    tip[:,:,2] = new_h[:,None]
    result = sampled + (tip-sampled)*ease((10.-d)/8.)[:,:,None]
    use = z<16.
    shaped[use] = result[use]
    return shaped.reshape(-1,3)-p


def nose(p):
    x,y,h = p.T
    d = np.zeros_like(p)
    # The source turns up early at the bridge. Frames at 2.00 and 3.50 s
    # place the tip lower. Keep a continuous transition into the closed lip.
    profile = curve(h, [(488,1003),(510,1002),(535,1002),(553,1002.7),
                       (565,1001.5),(578,997),(588,990.2),(596,981.4),
                       (602,972),(606,963.5),(609,958.3),(612,958.65),
                       (620,960.8),(631,966.3),(649,975.2),(659,978.7),
                       (665,978.1),(668,978.9),(678,988.7),(684,995),
                       (690,998.5),(698,1001),(710,1005)])
    strength = ease((h-492)/40)*ease((706-h)/17)*ease((1095-y)/60)
    width = 35+10*ease((h-566)/40)-13*ease((h-646)/43)
    d[:,1] = (profile-np.interp(h,heights,mid_y))*strength*g(x/width)
    d[:,1] += .5*g((h-610.)/2.1)*g(x/13)*strength
    return d


def orbital(p):
    """Roll the sclera into the temple without flattening the distant iris."""
    x,y,h = p.T
    r = np.abs(x)
    gate = ease((h-450)/50)*ease((610-h)/40)*ease((1185-y)/56)
    d = np.zeros_like(p)
    d[:,0] = np.sign(x)*gate*(2.7*ease((r-20)/24)*ease((89-r)/38)
            - 6.0*ease((r-140)/38)*ease((201-r)/18))
    d[:,1] = gate*curve(r, [(0,0),(18,0),(46,3.2),(72,3.5),(106,.7),
                                   (133,-.9),(157,-3.8),(175,-3.5),(198,0)])
    d[:,2] = gate*ease((r-22)/30)*ease((194-r)/23)*(
                -1.0*ease((h-549)/36)+1.3*ease((540-h)/32)
                - 4.3*ease((r-117)/57)*ease((h-529)/40))
    return d


def fringe(p, strand):
    # Seat the three tips and their seams closer to the bridge.
    # Retain the hairline, barrette and bob silhouette.
    x,y,h = p.T
    d = np.zeros_like(p)
    if strand == 6:
        amount = 22 + 10*ease((-x-30)/22) - 12*ease((-x-60)/26) - 6*ease((h-552)/21)
    elif strand == 7:
        amount = 10 + 6*ease((-x+12)/36) + 6*ease((h-530)/28)
    else:
        amount = 15*ease((527-h)/44)
    d[:,1] = amount*ease((h-414)/115)
    # Leave clearance even if the profile slider is completely off.
    d[:,1] -= 6.6*g((h-556)/23)*ease((50-np.abs(x))/22)
    if strand == 6:
        d[:,0] = 6*ease((h-495)/40)*ease((577-h)/18)
    if strand == 7:
        d[:,0] = 7*ease((h-482)/73)
        d[:,2] = -2*ease((h-502)/55)
    return d


def surface(rings, x, h):
    # Bilinear sampling of the real, already shaped skin.
    i = np.clip(np.searchsorted(heights,h)-1,0,len(heights)-2)
    t = (h-heights[i])/(heights[i+1]-heights[i])
    band = rings[:,:81,:]
    def sample(rows):
        return np.array([np.interp(abs(a),band[b,:,0],band[b,:,1])
                         for a,b in zip(x,rows)])
    return sample(i)*(1-t)+sample(i+1)*t


def detail(ob, p):
    # Keep the drawn accents seated on the new surface. Work with the tube
    # centre line to avoid flattening the line thickness in a side view.
    center = p.reshape(60,12,3).mean(1)
    x,y,h = center.T
    d = np.zeros_like(p)
    if ob.name == 'Mouth':
        r = np.abs(x)
        nx = x*.88
        nh = h+4.7+.85*(r/20)**2
        gap = 1.05+1.0*g(r/12)
        weight = .82-.80*ease((5.7-r)/3.3)
        d = (p-np.repeat(center,12,axis=0))*(np.repeat(weight,12)[:,None]-1.)
    else:
        nx = x*.76+.14
        nh = 624+(h-621)*.82
        gap = np.full_like(x,1.1)
    ny = surface(new_profile,nx,nh)-gap
    return d + np.repeat(np.column_stack((nx-x,ny-y,nh-h)),12,axis=0)


def disc(x,h,rx,rh,tilt,light,edge):
    # A small disc of regular quads in the surface's portrait coordinates.
    u,v = np.meshgrid(np.linspace(-1.,1.,21),np.linspace(-1.,1.,21))
    a = u*np.sqrt(1.-v*v*.5)
    b = v*np.sqrt(1.-u*u*.5)
    weight = ease((a*a+b*b-.28)/.72)[:,:,None]
    color = np.array(light)*(1.-weight)+np.array(edge)*weight
    return np.stack((x+rx*a,h+rh*b+tilt*a,a*a+b*b),axis=-1), color


def inlay(name, owner, driver, samples):
    """Attach the catchlights to their mesh using fixed interpolation weights.
    Follow every source key and retract underneath the surface at value zero.
    """
    uv, faces, rgba = [], [], []
    for grid,colors in samples:
        m,n = grid.shape[:2]
        idx = np.arange(m*n).reshape(m,n)[:-1,:-1]+len(uv)
        faces.extend(np.stack((idx,idx+n,idx+n+1,idx+1),axis=-1).reshape(-1,4).tolist())
        uv.extend(grid.reshape(-1,3))
        rgba.extend(colors.reshape(-1,3))
    x,h,r2 = np.array(uv).T
    basis,points = read(owner)
    if owner == head:
        # X is monotone on the front half of the ring.
        index = np.arange(len(basis)).reshape(340,320)[:,np.arange(-80,81)]
        rings = points[index]
        heights_local = rings[:,0,2]
        i = np.searchsorted(heights_local,h)-1
        t = (h-heights_local[i])/(heights_local[i+1]-heights_local[i])
        rows = rings[i,:,0]*(1.-t[:,None])+rings[i+1,:,0]*t[:,None]
        j = (rows<x[:,None]).sum(1)-1
        k = np.arange(len(x))
        s = (x-rows[k,j])/(rows[k,j+1]-rows[k,j])
    else:
        index = np.arange(len(basis)).reshape(90,156)
        if owner.location.x<0:
            index = index[:,::-1]
        panel = points[index]
        j = np.searchsorted(panel[0,:,0],x)-1
        k = np.arange(len(x))
        # The column edges bend slightly under the outer lid. Refine
        # horizontal weights after interpolating the vertical parameter.
        s = (x-panel[0,j,0])/(panel[0,j+1,0]-panel[0,j,0])
        for _ in range(4):
            heights_local = panel[:,j,2]*(1.-s)+panel[:,j+1,2]*s
            i = (heights_local<h).sum(0)-1
            t = (h-heights_local[i,k])/(heights_local[i+1,k]-heights_local[i,k])
            left = panel[i,j,0]*(1.-t)+panel[i+1,j,0]*t
            right = panel[i,j+1,0]*(1.-t)+panel[i+1,j+1,0]*t
            s = (x-left)/(right-left)
            if s.min()<0 or s.max()>1:
                j += (s>1).astype(int)-(s<0).astype(int)
                s = np.clip(s,0.,1.)
    assert min(s.min(),t.min())>=-.01 and max(s.max(),t.max())<=1.01
    ids = np.stack((index[i,j],index[i,j+1],index[i+1,j],index[i+1,j+1]),axis=1)
    wt = np.stack(((1-s)*(1-t),s*(1-t),(1-s)*t,s*t),axis=1)
    def sample(co):
        return (co[ids]*wt[:,:,None]).sum(1)
    behind = .27 + 1.35*r2
    co = sample(basis)+np.asarray(owner.location)
    co[:,1] += behind*unit
    center = co.mean(0)
    co -= center
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(),[],faces)
    me.update()
    attr = me.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
    c = np.column_stack((rgba,np.full(len(uv),255)))
    attr.data.foreach_set('color_srgb',(c/255.).astype('f').ravel())
    me.color_attributes.active_color = attr
    me.materials.append(bpy.data.objects['Nose'].data.materials[0])
    ob = bpy.data.objects.new(name,me)
    expression.objects.link(ob)
    ob.location = center
    for key in list(owner.data.shape_keys.key_blocks)[1:]:
        delta = (sample(coords(key.data))-sample(basis))/axes
        if key.name==driver:
            delta[:,1] -= behind+.42-.14*r2
        install(ob,co,key.name,delta)


def glints():
    for sign in [-1,1]:
        eye = bpy.data.objects['Eye | tidepool '+str(sign)]
        light,edge = (255,254,252),(246,241,240)
        inlay('Gleam | iris '+str(sign),eye,EYES,[
            disc(sign*133.3,560.7,5.4,3.1,sign*1.5,light,edge),
            disc(sign*74.5,561.5,3.65,2.4,-sign*.9,light,edge)])
    inlay('Gleam | nose',head,NOSE,[
        disc(-1.,606.,8.3,7.3,.3,(252,233,219),(244,220,209))])


def apply():
    global heights,radii,side_y,mid_y,new_profile
    bpy.context.view_layer.update()
    assert JAW not in head.data.shape_keys.key_blocks
    assert [k.name for k in head.data.shape_keys.key_blocks] == [
        'Basis','下半脸内收','脸颊与下颌收窄']
    basis,p = read(head)
    rings = p.reshape(340,320,3)
    heights = rings[:,0,2]
    radii = rings[:,80,0]
    side_y = rings[:,80,1]
    mid_y = rings[:,0,1]
    new_profile = (p+nose(p)).reshape(rings.shape)
    for name,fn in [(JAW,jaw),(NOSE,nose),(EYES,orbital)]:
        delta = fn(p)
        install(head,basis,name,chin(p,delta) if name == JAW else delta)
    for ob in expression.objects:
        basis,p = read(ob)
        install(ob,basis,JAW,jaw(p))
        if ob.name in ('Nose','Mouth'):
            install(ob,basis,NOSE,detail(ob,p))
        else:
            install(ob,basis,NOSE,nose(p))
            install(ob,basis,EYES,orbital(p))
    for ob in bpy.data.collections['04   Hair | fringe & accessories'].objects:
        if ob.name.startswith('Bangs'):
            suffix = ob.name.split('.')[-1]
            strand = int(suffix) if suffix.isdigit() else 0
            if 'seam' in ob.name:
                strand //= 2
            if strand in (6,7,8):
                basis,p = read(ob)
                install(ob,basis,EYES,fringe(p,strand))
    bpy.context.view_layer.update()
    glints()
    bpy.context.view_layer.objects.active = head
    head.select_set(True)
    head.active_shape_key_index = head.data.shape_keys.key_blocks.find(JAW)
    bpy.context.view_layer.update()


def save():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    if target.exists():
        raise FileExistsError(target)
    apply()
    assert len(bpy.data.scenes)==4 and bpy.context.scene.name == 'DS  01  |  Model'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            reg = area.spaces.active.region_3d
            reg.view_perspective='ORTHO'
            reg.view_rotation=Euler((math.pi/2,0,math.radians(36)), 'XYZ').to_quaternion()
            reg.view_location=Vector((0,-.043,1.448))
            reg.view_distance=.30*max(1.,area.width/max(1,area.height))
        elif area.type=='PROPERTIES':
            area.spaces.active.context='DATA'
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(
        filepath=str(target),compress=True,copy=True,relative_remap=False)
    print('Saved',target)


if __name__=='__main__':
    if '--' in sys.argv and 'preview' in sys.argv[sys.argv.index('--')+1:]:
        apply()
    else:
        save()
