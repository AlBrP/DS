"""Blender 4.3.2, run as a background script with DS_Girl_FaceSizeProfile.blend open."""
import math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Euler, Vector

root=Path(__file__).resolve().parents[1]
source=root.parent/'FaceSizeProfile'/'DS_Girl_FaceSizeProfile.blend'
target=root/'DS_Girl_FaceSizeCollar.blend'
cotton=bpy.data.collections['07   Uniform | cotton']
scale=np.array([.0018,.0018,-.0018])
origin=np.array([0.,840.,957.])
def sat(t):return np.clip(t,0.,1.)
def ease(t):
    t=sat(t)
    return t*t*(3.-2.*t)
def tint(a,b,t):
    return np.asarray(a)+(np.asarray(b)-np.asarray(a))*t[...,None]
def gauss(x):return np.exp(-x*x)
def coords(ob):
    data=np.empty((len(ob.data.vertices),3),'f')
    ob.data.vertices.foreach_get('co',data.ravel())
    return (data+ob.location[:])/scale+origin
def move(ob,p):
    xyz=(p-origin)*scale-ob.location[:]
    ob.data.vertices.foreach_set('co',xyz.astype('f').ravel())
    ob.data.update()
def colors(mesh,rgb):
    data=mesh.color_attributes.get('Pigment') or mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
    rgba=np.column_stack((rgb.reshape(-1,3)/255.,np.ones(len(mesh.vertices))))
    data.data.foreach_set('color_srgb',np.clip(rgba,0,1).astype('f').ravel())
    mesh.color_attributes.active_color=data

def spline(values,t):
    # Interpolate cross sections with limited tangents at the pressed creases.
    v=np.asarray(values,float)
    q=np.clip(t,0,len(v)-1)
    i=np.minimum(q.astype(int),len(v)-2)
    a=(q-i).reshape(q.shape+(1,)*(v.ndim-1))
    d=np.diff(v,axis=0)
    m=np.empty_like(v)
    m[0],m[-1]=d[0],d[-1]
    left,right=d[:-1],d[1:]
    m[1:-1]=np.divide(2*left*right,left+right,out=np.zeros_like(left),where=left*right>0)
    return v[i]+(v[i+1]-v[i])*ease(a)+a*(1-a)*((1-a)*m[i]-a*m[i+1])

def fabric(name,p,color,thickness,ink):
    # Fold the two sides into a single shell, with the back seam welded.
    p=np.concatenate((p[:0:-1]*[-1,1,1],p),axis=0)
    color=np.concatenate((color[:0:-1],color),axis=0)
    m,n=p.shape[:2]
    a=np.arange(m*n).reshape(m,n)[:-1,:-1].ravel()
    f=np.stack((a,a+n,a+n+1,a+1),axis=1)
    xyz=((p-origin)*scale).reshape(-1,3)
    mid=(m//2)*n
    if np.cross(xyz[mid+n]-xyz[mid],xyz[mid+1]-xyz[mid])[1]<0:
        f=f[:,::-1]
    mesh=bpy.data.meshes.new(name)
    ctr=xyz.mean(0)
    mesh.from_pydata((xyz-ctr).tolist(),[],f.tolist())
    mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    colors(mesh,color)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    obj.location=ctr
    cotton.objects.link(obj)
    mesh.materials.append(bpy.data.materials[cotton.name])
    obj.color=(*((color.mean((0,1))/255.)**2.2),1.)
    mod=obj.modifiers.new('Cotton | folded edge','SOLIDIFY')
    mod.thickness=.0018*thickness
    mod.offset=-1.
    mod.use_rim=True
    if ink:
        mesh.materials.append(bpy.data.materials['DS | soft ink'])
        mod=obj.modifiers.new('Ink | silhouette','SOLIDIFY')
        mod.thickness=.0018*ink
        mod.offset=1
        mod.use_flip_normals=True
        mod.material_offset=1
        mod.use_rim=False
        mod.show_viewport=False
    return obj

def fit_neck():
    # Extend the lower rings into the part of the chest exposed by the open shirt.
    neck=bpy.data.objects['Neck']
    p=coords(neck).reshape(72,96,3)
    x,y,h=p.transpose(2,0,1)
    a=np.arange(96)[None,:]*(2*np.pi/96)
    f=np.maximum(0,np.cos(a))
    t=sat((h-226.)/21.)
    h+=19.*t*t*f**1.7
    x+=t*t*np.sin(a)*(12.+3*f)
    y-=22.*t*t*f**2-5.*t*t*np.maximum(0,-np.cos(a))
    rgba=np.empty((72*96,4),'f')
    neck.data.color_attributes['Pigment'].data.foreach_get('color_srgb',rgba.ravel())
    c=rgba[:,:3].reshape(72,96,3)*255.
    skin=tint([202,160,158],[226,184,174],.95-.22*gauss(x/9)-.55*gauss((np.abs(x)-16)/6))
    c=tint(c,skin,ease((h-224.)/10.)*f**.4)
    colors(neck.data,c)
    move(neck,p)

def fit_band():
    # Fit both sides of the merino rib to the same neckline. The upper torso
    # meets the lower row of the rib, so the side stays closed in profile.
    band=bpy.data.objects['V rib | neckline']
    body=bpy.data.objects['Sweater | soft folds']
    n=180
    angle=np.arange(n)*2.*math.pi/n
    sine,cosine=np.sin(angle),np.cos(angle)
    t=np.minimum(np.arange(n),n-np.arange(n))/10.
    def ring(landmarks):
        p=spline(landmarks,t)
        p[:,0]*=np.sign(sine)
        return p
    top=ring([[0,795,262.5],[12,797.3,260.0],[22.6,804,254.1],[30.6,815.5,247.2],
              [36,829,239.9],[36.8,843,235.9],[32.2,854,234.8],[24.1,862,235.1],
              [12.9,867.2,235.6],[0,869,236]])
    bottom=ring([[0,788.2,272.7],[15.1,790.8,269.8],[28.8,798,264.2],[40.3,809,256.3],
                 [46.2,825.1,246.2],[47.4,842.2,240.6],[41.9,855,241.3],[31.5,864.9,243.6],
                 [16.7,870.6,245.6],[0,873.2,246.5]])
    # Round the centre of the crew neck on both edges of the rib.
    for line in (top,bottom):
        for v in [0,90]:
            ids=(v+np.arange(-10,11))%n
            line[ids,1:]=line[v,1:]+(line[v+10,1:]-line[v,1:])*(line[ids,:1]/line[v+10,0])**2
    def rgba(ob):
        c=np.empty((len(ob.data.vertices),4),'f')
        ob.data.color_attributes['Pigment'].data.foreach_get('color_srgb',c.ravel())
        return c[:,:3].copy()*255
    p=coords(body).reshape(178,n,3)
    col=rgba(body).reshape(178,n,3)
    def remap(p,u):
        j=np.arange(n)
        r=u.astype(int)
        return tint(p[r,j],p[r+1,j],u-r)
    # Follow the existing shoulder slope and retain the painted fabric below it.
    start=11.+28.*np.maximum(0.,cosine)**1.68+10.*np.maximum(0.,-cosine)**1.65
    i=np.arange(48)[:,None]
    idx=start+(47.-start)*(i-15)/32
    natural=remap(p,np.maximum(start-3,idx))
    fixed=remap(p,start)
    middle=tint(bottom,fixed,i/15.)
    q=tint(middle,natural,ease((i-11.)/8.))
    p[:48]=q
    col[:48]=remap(col,np.maximum(idx,0))
    move(body,p)
    colors(body.data,col)
    # Build the band with the same sample count at the lower seam.
    v=np.linspace(0,1,22)[:,None]
    q=tint(top,bottom,v)
    q+=np.sin(v*math.pi)[:,:,None]*np.stack([.38*sine,-.48*cosine,np.full(n,-.6)],axis=1)
    shade=rgba(band).reshape(-1,152,3)
    k=np.arange(n)*152/n
    shade=shade[np.round(v*(len(shade)-1)).astype(int),np.round(k)[None,:].astype(int)%152]
    band.modifiers[0].thickness=.0018*.37
    shade+=(-6.*gauss(v/.09)-3*gauss((1.-v)/.07)+1.2*np.cos(60*angle))[...,None]
    m=len(q)
    a=np.arange(m*n).reshape(m,n)[:-1]
    b=np.roll(a,-1,axis=1)
    faces=np.stack((a,a+n,b+n,b),axis=-1).reshape(-1,4)
    old=band.data
    mesh=bpy.data.meshes.new('Merino | ribbed neckband')
    mesh.from_pydata(((q-origin)*scale-band.location[:]).reshape(-1,3).tolist(),[],faces.tolist())
    for mat in old.materials:mesh.materials.append(mat)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    colors(mesh,shade)
    mesh.update()
    band.data=mesh
    if not old.users:bpy.data.meshes.remove(old)

# Each section goes from the neck fold to the free outer edge. The last
# section runs through the small return at the throat down to the point.
leaf=[
[[0,863,218],[0,864.3,220],[0,866,224],[0,867.5,228],[0,868,231.6]],
[[10,860,218.7],[11,861,220.6],[12.2,863,224],[13,864,228],[13.7,864.3,231.8]],
[[17,854,220],[18.2,855,221.4],[20,857,224.7],[21.6,858.3,229],[23.5,858.6,232.6]],
[[20,846,221.1],[21,846.6,222.2],[22.7,847.1,225.6],[25.7,848.2,230.9],[28,848.5,234]],
[[20.8,838,222.9],[22,838.3,223.6],[24.1,838.6,228.3],[27.4,838.9,233],[31,839.1,236.8]],
[[20.1,830,226.9],[22,830,227.4],[25,829.9,231.3],[29.4,829.3,236.2],[31.9,829,239]],
[[17.1,822.3,232.1],[19.1,821.8,232.1],[23.9,820.2,235.9],[29.9,819.2,241.2],[31.4,818.8,244.3]],
[[13.4,816.3,236.1],[15.3,815.2,235.9],[21.1,812.2,240.2],[28,808.9,246.1],[29.8,807,251.2]],
[[9.4,811.2,240.1],[11.9,809.5,239.9],[17,805.1,245.9],[24.5,799.9,253.7],[27.5,798.1,258.5]],
[[6.5,806.6,243.4],[9.1,805.7,244.6],[13.4,800.2,253.2],[19.6,793,262.4],[23.3,789.6,266.2]]]
def collar():
    u=np.linspace(0,9,145)
    v=np.linspace(0,4,69)
    p=spline(spline(leaf,u).swapaxes(0,1),v).swapaxes(0,1)
    x,y,h=p.transpose(2,0,1)
    a,b=np.broadcast_arrays(u[:,None],v[None,:])
    # Broad light plane on each pressed cotton point. Shade the fold over the shoulder.
    light=ease((a-5.2)/2.3)
    c=tint([195,189,198],[241,236,232],.22+.16*b/4+.60*light)
    c=tint(c,[249,246,241],.62*ease((h-241.)/18.))
    c=tint(c,[176,169,184],.28*gauss((b-.22)/.43)+.12*gauss((b-3.9)/.4))
    c=tint(c,[255,252,247],.31*ease((a-5.8-.28*b)/.62)*ease((7.9-a)/.68))
    c=tint(c,[67,60,69],.99*gauss(b/.155)*ease((a-4)/2.2))
    c=tint(c,[83,74,82],.86*gauss((9-a)/.064))
    # Pressed planes where the broad front faces turn over the shoulder.
    split=6.15+.26*b+.23*ease((b-2.)/.65)+.17*np.sin(2.5*b)
    c=tint(c,[194,187,199],.44*ease((split-a)/.12)*ease((a-4.)/1.6))
    c=tint(c,[249,246,240],.50*ease((a-split)/.18)*ease((8.6-a)/.9))
    c=tint(c,[149,143,152],.24*ease((b-3.38)/.4)*ease((7.63-a)/.54))
    c=tint(c,[88,79,88],.90*gauss((4.-b)/.09))
    return fabric('Oxford | folded point collar',p,c,.49,.30)

def shirt():
    # A second, lower shell runs inside the collar and tucks under the knit.
    # The two front edges meet just above the ribbing.
    edge=[[0,868.3,246],[16,865.3,246],[29,858,246],[36,847,246],
          [38.5,835,248],[37,825,250],[32,815,254],[25,807,258],
          [18.5,802,263],[11,798,266],[8,797.5,266.6],[5,797,267],
          [2.7,797,267.3],[1,797,267.4],[0,797,267.4]]
    opening=[[6.5,806.9,243.4],[5.3,805.4,247.9],[4.6,804.3,250.1],
             [2.4,803.5,251.7],[1.1,801.1,257.2],[0,799,260.9]]
    top=np.array([r[0] for r in leaf[:-1]]+opening,float)
    j=np.arange(len(top))
    top[:9,0]-=.25*np.sin(j[:9]*.34)
    top[:9,1]+=.29*np.tanh((j[:9]-4.)/2.)
    top[:9,2]+=.15
    a=np.linspace(0,14,211)
    b=np.linspace(0,1,52)
    u,v=np.broadcast_arrays(a[:,None],b[None,:])
    p=tint(spline(top,a)[:,None],spline(edge,a)[:,None],v)
    x,y,h=p.transpose(2,0,1)
    f=ease((u-6.)/3.)
    # Keep the stand inside the turn of the leaf, then ease it out into
    # the shirt shoulder just above the knit.
    turn=ease((u-1.)/2.)*ease((7.4-u)/1.6)
    x-=3.7*turn*4.*v*(1.-v)
    # Spread the yoke out from under the fold before it enters the knit.
    ledge=[[0,867,232.6],[13.,863.1,232.8],[22.,857.,233.3],[26.,847,234.8],
           [29.3,838.3,237.2],[30.,829,239.5],[29.7,818.5,244.5],[27,808,251]]
    tuck=[[0,868.1,236.8],[15,865.8,236.6],[27,859,236.1],[36.,847.,236.7],
          [37,837,238.3],[36.6,828,241.4],[32.,817.,248.1],[28,807.,254.5]]
    section=np.array([top[:8],ledge,tuck,edge[:8]],dtype=float)
    guided=spline(spline(section,np.interp(b,[0,.60,.79,1.],[0,1,2,3])).swapaxes(0,1),a)
    p[:]=tint(p,guided,ease((7.1-u)/1.65))
    y+=f*v*(1.-v)*1.6
    pleat=x-(7.-(h-250.)*.37)
    y-=.43*gauss(pleat/1.9)*f
    c=tint([181,174,185],[233,228,224],.25+.68*ease((h-229)/26.))
    c=tint(c,[255,250,245],f*(.26*gauss(pleat/2.4)+.34*gauss((x-13)/3)))
    c=tint(c,[151,146,158],.48*f*gauss((x-10.-(h-246.)*.42)/3.)+.3*gauss(v/.1))
    # Folded facing and the narrow turned-under placket.
    fold=ease((h-248.)/6.)*f
    c=tint(c,[190,185,194],fold*.44*ease((pleat-1.0)/.55))
    c=tint(c,[189,184,190],fold*.42*ease((-pleat-1.6)/.7))
    c=tint(c,[235,231,227],fold*.28*ease((pleat+1.8)/.3)*ease((1.1-pleat)/.45))
    c=tint(c,[130,121,134],.32*gauss((x-9.5-.49*(h-245.))/.43)*f)
    c=tint(c,[167,162,176],f*.12*ease((h-253.2-.64*x)/.47)*ease((258.+.38*x-h)/.75)*ease((7.2-x)/1.8))
    c=tint(c,[250,247,240],f*.47*ease((h-251.+.18*x)/.51)*ease((255.+.5*x-h)/.44)*gauss((x-4)/4))
    c=tint(c,[246,241,233],f*.39*ease((h-266.+.85*x)/.55)*ease((269.-.78*x-h)/.5))
    c=tint(c,[139,134,150],.15*ease((h-249)/6)*gauss((x-10.+(h-253.)*.6)/.33)*f)
    c=tint(c,[67,60,68],.97*gauss(v/.05)*ease((u-8.)/1.))
    c=tint(c,[155,144,147],.52*gauss((14.-u)/.36))
    return fabric('Oxford | open stand and shirt fronts',p,c,.38,.11)

def shape_front():
    # Carry the throat fold forward, and set the points down on the sweater.
    # Use a shared bend first, then fit each layer at the turn of the collar.
    for ob in [bpy.data.objects[n] for n in ('Neck','Sweater | soft folds','V rib | neckline')]+list(cotton.objects):
        p=coords(ob)
        x,y,h=p.T
        front=ease((835.-y)/23.)*ease((49.-np.abs(x))/26.)
        bend=np.interp(h,[220.,226.,232.,238.,243.,247.,253.,259.,265.,268.,274.,281.],
                         [0.,-.6,-3.2,-6.7,-8.,-6.8,-3.,.3,3.9,4.2,2.4,0.],left=0.,right=0.)
        y+=front*bend
        if ob.name.startswith('Oxford | folded'):
            y+=2.65*ease((h-249.)/17.)
        elif ob.name.startswith('Oxford | open') or ob.name=='Neck':
            y-=front*ease((h-239.)/15.)*ease((13.-np.abs(x))/9.)*3.5
            if ob.name=='Neck':
                depth=np.interp(h,[227.,234.,241.,244.,250.,255.,260.,263.,266.],
                                [0.,2.,6.5,7.0,4.7,3.,1.4,.5,0.],left=0.,right=0.)
                y-=front*depth*ease((15.-np.abs(x))/8.)
        elif ob.name in ('V rib | neckline','Sweater | soft folds'):
            y-=front*ease((h-238.)/16.)*ease((282.-h)/17.)*ease((18.-np.abs(x))/12.)*3.0
        move(ob,p)

def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    assert len(cotton.objects)==5 and all(o.name.startswith('Oxford |') for o in cotton.objects)
    for obj in list(cotton.objects):
        mesh=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
    fit_neck()
    fit_band()
    shirt()
    folded=collar()
    shape_front()
    bpy.context.view_layer.update()
    if target.exists(): raise FileExistsError(target)
    for o in bpy.context.selected_objects:o.select_set(False)
    folded.select_set(True)
    bpy.context.view_layer.objects.active=folded
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active
            r=sp.region_3d
            r.view_rotation=Euler((math.pi/2,0,0),'XYZ').to_quaternion()
            r.view_location=Vector((0,-.019,1.318))
            r.view_perspective='ORTHO'
            r.view_distance=.127*max(1.,a.width/max(1,a.height))
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)

if __name__=='__main__':build()
