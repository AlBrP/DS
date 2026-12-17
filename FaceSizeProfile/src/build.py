"""Run with Blender 4.3.2 -b FaceSize/DS_Girl_FaceSize.blend -P FaceSizeProfile/src/build.py."""
from pathlib import Path
import math
import sys
import bpy
import numpy as np
from mathutils import Euler,Vector

base = Path(__file__).resolve().parents[1]
source = base.parent / 'FaceSize' / 'DS_Girl_FaceSize.blend'
target = base / 'DS_Girl_FaceSizeProfile.blend'
unit = .0018*.233
axes = np.array([unit,unit,-unit])
origin = np.array([0.,-1210*unit,742*.0018+766*unit])
head = bpy.data.objects['Head | cheek planes & nose']
mouth = bpy.data.objects['Mouth']
hair_key = '刘海弧度'
lip_key = '唇线弧度'


def ease(v):
    t = np.clip(v,0.,1.)
    return t*t*(3.-2.*t)


def curve(x, values, q):
    """Natural cubic spline, with arbitrary trailing axes for the strand seams."""
    x = np.asarray(x,dtype=float)
    values = np.asarray(values,dtype=float)
    dim = values.shape[1:]
    y = values.reshape(len(x),-1)
    dx = np.diff(x)
    slopes = np.diff(y,axis=0)/dx[:,None]
    m = np.zeros_like(y)
    mat = np.diag(2.*(dx[1:]+dx[:-1]))+np.diag(dx[1:-1],1)+np.diag(dx[1:-1],-1)
    m[1:-1] = np.linalg.solve(mat,6.*np.diff(slopes,axis=0))
    t = np.clip(q,x[0],x[-1]).ravel()
    i = np.clip(np.searchsorted(x,t)-1,0,len(x)-2)
    b = ((t-x[i])/dx[i])[:,None]
    a = 1.-b
    v = a*y[i] + b*y[i+1] + (dx[i,None]**2/6.)*((a**3-a)*m[i]+(b**3-b)*m[i+1])
    return v.reshape(q.shape+dim)


def read(ob):
    def array(data):
        p = np.empty((len(data),3),'f')
        data.foreach_get('co',p.ravel())
        return p.astype(float)
    keys = ob.data.shape_keys
    if keys:
        basis = array(keys.reference_key.data)
        p = basis.copy()
        for k in list(keys.key_blocks)[1:]:
            assert k.relative_key==keys.reference_key and not k.mute
            p += k.value*(array(k.data)-basis)
    else:
        basis = p = array(ob.data.vertices)
    return basis,(p+np.asarray(ob.location)-origin)/axes


def install(ob,basis,delta,name):
    assert np.isfinite(delta).all() and delta.shape==basis.shape
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis',from_mix=False)
    k = ob.shape_key_add(name=name,from_mix=False)
    k.data.foreach_set('co',(basis+delta*axes).astype('f').ravel())
    k.value = 1.
    connect(k,'value',name)


def connect(owner,field,name):
    """A built-in driver works even with Python script execution disabled."""
    driver = owner.driver_add(field).driver
    driver.type = 'AVERAGE'
    v = driver.variables.new()
    v.type = 'SINGLE_PROP'
    v.targets[0].id = head
    v.targets[0].data_path = '["'+name+'"]'


# Profile stations on the original head drawing. Individual locks separate
# as they descend, then turn in at different heights above the eye.
stations = [175,193,210,240,285,345,400,445,485,515,540,560,575,590]
guides = [
 [1108,1084,1053,1026,1013,1012,1021,1030,1038,1040,1045,1054,1060,1066],
 [1100,1075,1040,1002,977,962,965,977,995,1008,1026,1038,1050,1060],
 [1090,1064,1036,1000,978,964,971,997,1022,1036,1045,1054,1061,1068],
 [1100,1074,1041,1011,998,1007,1025,1042,1068,1085,1090,1095,1100,1105],
 [1085,1064,1037,999,963,941,939,952,991,1044,1068,1080,1095,1105],
 [1080,1059,1033,991,951,930,928,943,970,989,998,998,1010,1022],
 [1090,1064,1036,997,975,961,962,978,988,994,1000,1008,1020,1035],
 [1085,1059,1034,995,962,946,943,950,963,972,976,981,992,1007],
 [1082,1056,1028,987,949,924,911,907,911,919,931,949,967,986],
]


def comb(p,idx):
    x,y,h = p.transpose(2,0,1)
    # Redistribute the tightly packed rings at the old angled root.
    rows = np.arange(len(p))[:,None]
    angle = 2*np.pi*np.arange(p.shape[1])[None,:]/p.shape[1]
    xc = x.mean(axis=1,keepdims=True)
    width = (x.max(axis=1,keepdims=True)-x.min(axis=1,keepdims=True))*.5
    hc = h.mean(1,keepdims=True)
    root = 202.+(hc[0]-198.)*.76
    rise = root+(hc[42]-root)*rows/42.
    blend = ease((43-rows)/24.)
    nh = h+(rise-hc)*blend
    nh += (hc-h)*blend*.73
    if idx==6:
        nh -= 12.*ease((rows-71.)/40.)
    if idx==7:
        nh -= 7.*ease((rows-78.)/33.)
    thickness = width*[.32,.38,.36,.30,.34,.38,.36,.39,.205][idx]
    ny = curve(stations,guides[idx],nh)
    ny += .00165*(x*x-xc*xc)-thickness*np.cos(angle)
    if idx==2:
        anchor = 1064.-1.97*(nh-root)-.72*width*np.cos(angle)
        ny += (anchor-ny)*ease((28.-rows)/20.)
    elif idx in (0,3):
        ny += (y+15.-ny)*ease((29.-rows)/29.)
        ny -= .56*width*np.cos(angle)*ease((30.-rows)/20.)
    else:
        anchor = 1063.+.0016*x*x-1.84*(nh-root)-thickness*np.cos(angle)
        ny += (anchor-ny)*ease((13.-rows)/13.)
    if idx in [0,1,2,3]:
        ny += (y-ny)*ease((h-335)/128.)
    if idx==1:
        ny += 2*ease((nh-370)/72.)*ease((510-nh)/26.)
    if idx==4:
        ny += (y-ny)*ease((h-402)/93.)
    if idx==6:
        ny -= 10.*ease((rows-70.)/25.)*ease((126.-rows)/30.)
        ny -= .53*width*np.cos(angle)*ease((rows-74.)/13.)
    if idx==7:
        ny += 3.25*ease((rows-80.)/30.)
        nh -= 4.*ease((rows-79.)/32.)
    return np.stack((x,ny,nh),axis=-1)


def bangs():
    def get(label,n):
        return bpy.data.objects[label+' | tapered ribbon'+('.%03d'%n if n else '')]
    for j in range(9):
        ob = get('Bangs',j)
        basis,p = read(ob)
        p = p.reshape(112,56,3)
        delta = comb(p,j)-p
        install(ob,basis,delta.reshape(-1,3),hair_key)
        for k,edge in enumerate([9,47]):
            seam = get('Bangs seam',j*2+k)
            basis,q = read(seam)
            path = delta[16:-3,edge]
            offsets = curve(np.linspace(0.,1.,len(path)),path,np.linspace(0.,1.,70))
            install(seam,basis,np.repeat(offsets,6,axis=0),hair_key)


def skin(rings,x,h):
    rows = rings[:,0,2]
    i = np.searchsorted(rows,h)-1
    t = (h-rows[i])/(rows[i+1]-rows[i])
    def side(idx):
        return np.array([np.interp(abs(u),rings[j,:81,0],rings[j,:81,1])
                         for u,j in zip(x,idx)])
    return side(i)*(1-t)+side(i+1)*t


def lip_ink(x):
    """Taper the ink at grazing angles using the outward direction along the lip."""
    sides = np.sign(x)*ease(np.abs(x)/.51)
    dirs = np.stack((1.22*sides,-np.ones_like(x),np.zeros_like(x)),axis=1)
    attr = mouth.data.attributes.new('Lip outward','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.repeat(dirs,12,axis=0).astype('f').ravel())
    mat = mouth.data.materials[0].copy()
    mat.name = 'DS | lip ink'
    mouth.data.materials[0] = mat
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    def create(kind,x,y):
        node = nodes.new('ShaderNode'+kind)
        node.location = (x,y)
        return node
    out = next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
    out.location = (900,100)
    ink = next(n for n in nodes if n.type=='EMISSION')
    blank = create('BsdfTransparent',240,-10)
    inc = create('NewGeometry',-890,-340)
    ob = create('VectorTransform',-660,-340)
    ob.vector_type='VECTOR'
    ob.convert_from='WORLD'
    ob.convert_to='OBJECT'
    link(inc.outputs['Incoming'],ob.inputs[0])
    surface = create('Attribute',-660,-620)
    surface.attribute_name=attr.name
    dot = create('VectorMath',-395,-365)
    dot.operation='DOT_PRODUCT'
    link(ob.outputs[0],dot.inputs[0])
    link(surface.outputs['Vector'],dot.inputs[1])
    fade = create('MapRange',-155,-360)
    fade.interpolation_type='SMOOTHSTEP'
    for i,value in enumerate([.02,.51,1.,0.],start=1):
        fade.inputs[i].default_value=value
    link(dot.outputs['Value'],fade.inputs[0])
    fac = create('Math',140,-340)
    fac.operation='MULTIPLY'
    link(fade.outputs[0],fac.inputs[0])
    fac.inputs[1].default_value=1.
    connect(fac.inputs[1],'default_value',lip_key)
    mix = create('MixShader',600,115)
    link(fac.outputs[0],mix.inputs[0])
    link(ink.outputs[0],mix.inputs[1])
    link(blank.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs['Surface'])


def lips():
    basis,p = read(head)
    x,y,h = p.T
    # Local volume supports the lip arc. Keep chin, cheek width and nose fixed.
    r = np.abs(x)
    gate = ease((h-650)/29.)*ease((711-h)/27.)*ease((1100-y)/52.)
    nose_to_chin = curve([655.,661.,666.,671.,677.,681.,684.,689.,694.,699.,706.],
                         [980.,981.2,983.2,985.7,988.05,991.45,995.35,996.55,997.4,1000.0,1003.5],h)
    # Ease the lip roll into the cheek just behind each mouth corner.
    radial = curve([0.,2.5,5.,10.,15.,20.,23.,27.,35.,45.,60.,75.],
                   [0.,.28,1.04,3.21,5.59,7.92,9.23,10.78,13.72,17.14,22.8,30.5],r)
    d = np.zeros_like(p)
    d[:,1] = gate*(nose_to_chin+radial-y)*ease((86.-r)/54.)
    rings = (p+d).reshape(340,320,3)
    install(head,basis,d,lip_key)
    # Let the face outline taper at the lip junction, like the reference.
    ink = head.modifiers['Ink | silhouette']
    weight = ease((54.-r)/21.)*ease((h-670.)/10.)*ease((690.-h)/9.)*ease((1100-y)/52.)
    mask = head.vertex_groups.new(name='Lips | contour fade')
    steps = np.rint(255.*weight).astype(int)
    for step in np.unique(steps[steps>0]):
        mask.add(np.flatnonzero(steps==step).tolist(),1.-.73*float(step)/255.,'REPLACE')
    mod = head.modifiers.new('Lips | contour fade','VERTEX_WEIGHT_MIX')
    mod.vertex_group_a = ink.vertex_group
    mod.vertex_group_b = mask.name
    mod.mix_mode = 'MUL'
    mod.mix_set = 'AND'
    mod.mask_constant = 1.
    mod.show_viewport = False
    connect(mod,'mask_constant',lip_key)
    head.modifiers.move(len(head.modifiers)-1,0)
    basis,old = read(mouth)
    cent = old.reshape(60,12,3).mean(1)
    x = cent[:,0]*1.11
    t = np.abs(x)/22.2
    h = 680.15+3.55*ease((t-.06)/.98) - .35*x/22.2
    depth = .32+.34*(1.-t*t)
    # Sweep a tapered, flattened stroke directly on the lip surface.
    rad = curve([0,.18,.44,.73,.90,1.],[.32,.63,1.16,1.30,.87,.16],t)
    a = np.arange(12)[None,:]*2.*np.pi/12
    hh = h[:,None]-rad[:,None]*np.sin(a)
    xx = np.broadcast_to(x[:,None],hh.shape)
    yy = skin(rings,xx.ravel(),hh.ravel()).reshape(hh.shape)
    yy -= depth[:,None]+.18*rad[:,None]*np.cos(a)
    new = np.stack((xx,yy,hh),axis=-1).reshape(-1,3)
    install(mouth,basis,new-old,lip_key)
    lip_ink(x/22.2)


def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    bpy.context.view_layer.update()
    assert hair_key not in head and lip_key not in head
    for name,description in ((hair_key,'0 为 FaceSize 原版，1 为顺圆的刘海及发梢'),
                             (lip_key,'0 为 FaceSize 原版，1 为贴合唇面的弧线及描边')):
        head[name] = 1.
        head.id_properties_ui(name).update(min=0.,max=1.,default=1.,precision=2,description=description)
    bangs()
    lips()
    bpy.context.view_layer.update()
    if '--' in sys.argv and 'preview' in sys.argv:
        return
    if target.exists():
        raise FileExistsError(target)
    bpy.context.view_layer.objects.active=head
    head.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            reg=area.spaces.active.region_3d
            reg.view_rotation=Euler((math.pi/2,0,math.pi/2),'XYZ').to_quaternion()
            reg.view_location=Vector((0,-.018,1.457))
            reg.view_perspective='ORTHO'
            reg.view_distance=.335*max(1.,area.width/max(1,area.height))
        elif area.type=='PROPERTIES':
            area.spaces.active.context='OBJECT'
    result = bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,
                                         relative_remap=False,copy=True)
    assert 'FINISHED' in result


if __name__=='__main__':
    build()
