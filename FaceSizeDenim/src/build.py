"""Blender 4.3.2. Open DS_Girl_FaceSizeHands.blend in background and use -- save."""
import bpy,bmesh,sys,math
import numpy as np
from pathlib import Path
folder=Path(__file__).resolve().parents[1]
source=folder.parent/'FaceSizeHands'/'DS_Girl_FaceSizeHands.blend'
target=folder/'DS_Girl_FaceSizeDenim.blend'
scale=np.array([.0018,.0018,-.0018])
origin=np.array([0.,840.,957.])
palette=dict(np.load(Path(__file__).with_name('denim.npz')))
def smooth(q):
    q=np.clip(q,0,1)
    return q*q*(3-2*q)

def bell(t):
    return np.exp(-t*t)

def fit(rows,q):
    """Shape-preserving interpolation of measured sections in drawing coordinates."""
    a=np.asarray(rows,float)
    x,y=a[:,0],a[:,1:]
    dx=np.diff(x)[:,None]
    d=np.diff(y,axis=0)/dx
    m=np.empty_like(y)
    m[0],m[-1]=d[0],d[-1]
    l,r=d[:-1],d[1:]
    m[1:-1]=np.divide(2*l*r,l+r,out=np.zeros_like(l),where=l*r>0)
    t=np.clip(q,x[0],x[-1])
    i=np.clip(np.searchsorted(x,t)-1,0,len(x)-2)
    u=(t[...,None]-x[i,None])/dx[i]
    v=y[i]+(y[i+1]-y[i])*smooth(u)+dx[i]*u*(1-u)*((1-u)*m[i]-u*m[i+1])
    return np.moveaxis(v,-1,0)

def read(ob):
    assert ob.data.shape_keys is None
    a=np.empty((len(ob.data.vertices),3),'f')
    ob.data.vertices.foreach_get('co',a.ravel())
    return (a+ob.location[:])/scale+origin

def write(ob,p):
    local=(p.reshape(-1,3)-origin)*scale-ob.location[:]
    ob.data.vertices.foreach_set('co',local.astype('f').ravel())
    ob.data.update()

def sweater():
    ob=bpy.data.objects['Sweater | soft folds']
    p=read(ob).reshape(178,180,3)
    x,y,h=p.transpose(2,0,1)
    a=np.arange(180)[None,:]*(2*np.pi/180)
    sn,cs=np.sin(a),np.cos(a)
    z=h[:,0:1].copy()
    # Leave the collar, shoulder and armhole loops exactly where they were.
    f=smooth((z-323)/58.)
    w,d,cy=fit([[323,61.,53.,822],[355,62.,51.,823],[375,66.,53.,824],
                [391,69.,55.,824],[404,74.,57.,825],[413,82.,60.,826],
                [418,81.,59.,826],[425,78.4,59.6,828],[435,76.2,59.,829]],z)
    fold=.8*np.sin(7*a+z*.051)+.5*np.sin(13*a-z*.047)+1.58*np.sin(z*.265+1.6*np.sin(3*a))*bell((z-406)/24)
    x+=f*((w+fold)*sn-x)
    y+=f*(cy-(d+fold)*cs-y)
    h+=31.*smooth((z-327.)/108.)+2.7*sn**2*smooth((z-405)/28.)
    write(ob,p)
    ob=bpy.data.objects['Waist | knit rib']
    a=np.arange(224)[None,:]*(2*np.pi/224)
    sn,cs=np.sin(a),np.cos(a)
    v=np.linspace(0.,1.,27)[:,None]
    rad=75.9+3.65*v+.17*np.cos(a*92)
    depth=59.6+4.05*v+.11*np.cos(a*92)
    write(ob,np.stack([rad*sn,829+2*v-depth*cs,459+22.6*v-4.3*sn**2+1.2*np.minimum(0,cs)],axis=-1))
    # The two white points poke out below the front. Back stays tucked.
    ob=bpy.data.objects['Oxford | split hem']
    a=np.arange(152)[None,:]*(2*np.pi/152)
    sn,cs=np.sin(a),np.cos(a)
    v=np.linspace(0,1,44)[:,None]
    front=np.maximum(cs,0)
    tip=np.abs(sn)
    l=470.-2.6*sn**2+front**2*np.interp(tip,[0,.089,.204,.222,.26,.40,.59,.78,.96],[1.,10.,30.8,31.2,30.,25.3,18.6,13.2,0.])
    h=446.+(l-446.)*v
    w=68.+.281*(h-446)
    d=49.9+.245*(h-446)
    write(ob,np.stack([w*sn,830+.04*(h-446)-d*cs,h],axis=-1))
    cotton=ob.data.color_attributes['Pigment'].data
    shades=np.empty(len(cotton)*4,'f')
    cotton.foreach_get('color_srgb',shades)
    tone=shades.reshape(44,152,4)
    shade=16.*bell((h-481)/5.3)+13.*bell((tip-.34)/.034)+5.*bell((tip-.205)/.055)
    tone[:,:,:3]-=shade[...,None]/255
    cotton.foreach_set('color_srgb',shades)

# Reference scan lines, inner/outer contours, front and back of the trouser leg.
sections=[
 [598,3,83,778,890],[616,4.9,82.3,779,886],[640,7,81.4,781,884],
 [675,10,79.1,785,881],[714,13.6,76.9,789,877],[727,14.3,76.9,790,877],
 [739,13.2,79.1,791,881],[749,14.7,77.2,793,881.7],[760,16.2,76.35,794.3,883.],
 [784,16.4,79.4,798.4,886.],[810,16.,81.5,801,891.],[844,14.8,83.7,804.,895.],
 [879,12.6,84.5,806,896.3],[902,11.,85.4,806.5,896.8],[919,10.2,87.7,800,897.],
 [934,10.5,90.1,793.5,897.5],[943,8.8,90.2,789.,898.],[957,5.3,90.,787.7,902.],
 [963,6.1,88.9,784.5,901.],[977,10.6,85.8,785.,897.],[987,11.,85.7,786.,896.],
 [998,11.,85.,785.5,895.],[1011,12.,83.2,786.,895.]]
def cloth(x,y,r,s,c,sign,fold=0):
    def rgb(name,p,h):
        arr=palette[name]
        return arr[np.clip(np.rint(h-550),0,466).astype(int),np.clip(np.rint(p+112),0,224).astype(int)].astype(float)
    inn,out,near,far=fit(sections,r)
    refwidth=np.interp(r,[598,715,763,865,905,943,960,980,1011],[89,82,83,94,95,100,101,98,96])
    gap=np.interp(r,[598,640,715,763,825,900,937,960,980,1011],[3,8,17,19,20,17,17,11,20,22])
    u=np.clip((x-inn)/(out-inn),0,1)
    px=gap+5.5+u*(refwidth-gap-10.)
    px=px+(x*1.048-px)*(1-smooth((r-596.)/23.))
    f=rgb('front',sign*px,r)
    b=rgb('back',-sign*px,r+4.)
    profile=rgb('profile',np.interp(r,[580,660,715,810,884,941,970,1011],[-79,-72,-65,-51,-44,-53,-54,-45])+
                (y-near)/(far-near)*np.interp(r,[580,640,715,810,884,941,970,1011],[109,99,86,90,90,101,109,96]),r+3)
    color=f*smooth((c+.44)/.88)[...,None]+b*(1-smooth((c+.44)/.88))[...,None]
    weight=np.maximum(s,0)**3*.94*smooth((r-595.)/38.)
    # Keep strand colors away from the outline pixels of the source.
    inside=smooth((-s-.51)/.43)*smooth((r-605.)/25.)
    mid=rgb('front',sign*(gap+12.),np.minimum(r,978))
    mid=.34*mid+.66*rgb('back',-sign*(gap+13.),np.minimum(r,994))
    color+=inside[...,None]*(mid-6.-color)
    color+=smooth((r-974.)/33.)[...,None]*.74*(rgb('back',-sign*px,np.minimum(r,1004))-color)
    color=color+(profile-color)*weight[...,None]
    twill=1.24*np.sin(2.1*r+4*s)+1.08*np.cos(60*s+.31*r)
    return color+(twill+fold-4.*np.maximum(0,-s)**3)[...,None]

def shape(sign):
    # One D-shaped loop at the fork, then one continuous tube per leg.
    a=np.arange(-18,90)[None,:]*np.pi/54
    sn=np.sin(a);cs=np.cos(a)
    z=np.linspace(598,1011,305)[:,None]
    inner,outer,near,far=fit(sections,z)
    center=(inner+outer)/2
    radius=(outer-inner)/2

    lift=smooth((z-912)/99)
    q=z+6.5*np.sin(a*2+.65*sign)*bell((z-741)/29.)+6.*np.sin(2*a+.72*sign)*bell((z-945)/37.)
    # Folds across knees, then diagonally over the shoes.
    ripple=(1.04*bell((q-739)/6)-1.14*bell((q-747)/5)+.92*bell((q-760)/5))
    crease=q+17.*sn*cs+4.2*np.sin(3*a+.4*sign)
    ripple+=1.95*bell((crease-937)/8.)-2.02*bell((crease-949)/5.)+2.48*bell((crease-958)/7.)-1.5*bell((crease-970)/6.)
    ripple+=1.6*np.sin(a*5+z*.045+sign*.53)*bell((z-954)/47.)
    ripple+=.57*np.sin(6*a+z*.025)+.41*np.sin(4*a-z*.054)
    ripple*=smooth((z-598)/25.)*(1-.43*lift)
    x=center+(radius+ripple)*sn
    y=(near+far)/2-((far-near)/2+ripple)*cs
    h=.949*z-39.6+0*a
    h-=lift*(31.65*np.maximum(cs,0)**1.54+9.*sn**2+4.9*np.maximum(-sn,0)**3+2.+1.48*np.sin(4*a+sign))
    # Make a rounded crotch and merge the inner edges of the left and right panels.
    f=1.-smooth((z-598)/31)
    outer_x=83.*(sn+np.sin(np.pi/3))/(1+np.sin(np.pi/3))
    outer_y=834.-56.*cs
    outer_x[:,90:]=0.
    outer_y[:,91:]=np.linspace(862,806,19)[1:-1]
    outer_x[:,[0,90]]=0.
    x=x+f*(outer_x-(43+40*sn))
    y=y+f*(outer_y-(834-56*cs))
    h+=f*(5.6*np.maximum(0,-sn)**4-8.*np.maximum(0,sn)**2)
    # The back of the leg runs slightly farther down than the lace opening.
    col=cloth(x,y,z,sn,cs,sign,3.2*ripple)
    # The falling folds are more defined above the ankle.
    col+=(1.1*np.cos(8*a+.018*z)+1.4*np.sin(5*a-.01*z)+
          2.6*bell((crease-934)/6.)-3.3*bell((crease-948)/4.))[...,None]
    def darken(v):
        nonlocal col
        col-=v[...,None]
    darken(8.5*bell((z-1000)/1.75)+4.8*bell((z-1009)/1.7))
    darken(8.*bell((a-np.pi/2+.035)/.048)+6.*bell((a-1.5*np.pi)/.04))
    col+=3.6*bell((a-np.pi/2-.036)/.046)[...,None]
    return np.stack([sign*x,y,h],axis=-1),col

def hip(sign,lower):
    a=np.linspace(0,np.pi,91)[None,:]
    s,c=np.sin(a),np.cos(a)
    z=np.linspace(459.,527.9,54)[:,None]
    w,cy,d=fit([[459,70,830,51],[476,75.4,831,55.],[487,79.,832,57],[505,82.5,833,58.],[528,83,834,56]],z)
    f=smooth((z-474)/54)
    x=w*s+f*(abs(lower[0,:91,0])-83*s)
    y=cy-d*c+f*(lower[0,:91,1]-(834-56*c))
    h=z+f*(lower[0,:91,2]-527.9)
    r=(h+39.6)/.949
    col=cloth(x,y,r,s,c,sign)
    col-=(8.5*bell(x/1.28)+3.4*bell((x-9)/.85)*np.maximum(c,0)**6+4.*bell((h-483)/5.))[...,None]
    return np.stack([sign*x,y,h],axis=-1)[:-1],col[:-1]

def jeans():
    ob=bpy.data.objects['Denim | hip yoke']
    group=ob.users_collection[0]
    for obj in list(group.objects):
        if obj!=ob:bpy.data.objects.remove(obj,do_unlink=True)
    group.name='10   Jeans | indigo'
    surface=[];colors=[];polys=[]
    offset=0
    def panel(positions,tones):
        nonlocal offset
        n=tones.size//3
        ids=np.arange(offset,offset+n).reshape(positions.shape[:2])
        offset+=n
        surface.append(positions.reshape(-1,3));colors.append(tones.reshape(-1,3))
        return ids
    def join(ids):
        polys.extend(np.stack([ids[:-1,:-1],ids[1:,:-1],ids[1:,1:],ids[:-1,1:]],axis=-1).reshape(-1,4).tolist())
    for sign in (1,-1):
        p,rgb=shape(sign)
        a=panel(p,rgb)
        b=panel(*hip(sign,p))
        if sign==1:
            first=a[0].copy();middle=b[:,[0,-1]].copy()
        else:
            a[0,90:]=first[90:];a[0,0]=first[0]
            b[:,[0,-1]]=middle
        join(np.column_stack([a,a[:,0]]))
        join(np.vstack([b,a[0,:91]]))
    mesh=bpy.data.meshes.new('Denim | wide leg')
    pos=(np.vstack(surface)-origin)*scale-ob.location[:]
    ids,rel=np.unique(np.array(polys).ravel(),return_inverse=True)
    mesh.from_pydata(pos[ids].tolist(),[],rel.reshape(-1,4).tolist())
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    assert all(v.is_manifold for v in bm.verts)
    assert sum(e.is_boundary for e in bm.edges)==180+216
    bm.to_mesh(mesh);bm.free()
    for m in ob.data.materials:mesh.materials.append(m)
    color=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
    color.data.foreach_set('color_srgb',np.column_stack((np.vstack(colors)[ids]/255,np.ones(len(ids)))).astype('f').ravel())
    mesh.color_attributes.active_color_index=0
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    mesh.update()
    ob.data=mesh
    ob.name='Denim | wide leg'
    ob.modifiers[0].thickness=.00132
def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    sweater()
    jeans()
    bpy.data.objects['Sweater | soft folds'].id_properties_ui('四肢轮廓').update(description='调整袖子、手腕位置及鞋袜。连体手掌和宽松牛仔裤保持新版造型。')
    bpy.context.view_layer.update()
    if '--' not in sys.argv or 'save' not in sys.argv:return
    if target.exists():raise FileExistsError(target)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
if __name__=='__main__':build()
