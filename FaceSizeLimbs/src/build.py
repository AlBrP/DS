"""Run in Blender 4.3.2 with DS_Girl_FaceSizeCollar.blend as the source."""
from pathlib import Path
import math,sys
import bpy
import numpy as np
from mathutils import Vector,Euler

root=Path(__file__).resolve().parents[1]
source=root.parent/'FaceSizeCollar'/'DS_Girl_FaceSizeCollar.blend'
target=root/'DS_Girl_FaceSizeLimbs.blend'
scale=np.array([.0018,.0018,-.0018])
origin=np.array([0.,840.,957.])
key='四肢轮廓'
control=bpy.data.objects['Sweater | soft folds']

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

def install(ob,p):
    xyz=(p.reshape(-1,3)-origin)*scale-ob.location[:]
    assert len(xyz)==len(ob.data.vertices) and np.isfinite(xyz).all()
    ob.shape_key_add(name='Basis',from_mix=False)
    k=ob.shape_key_add(name=key,from_mix=False)
    k.data.foreach_set('co',xyz.astype('f').ravel())
    k.value=1.
    ob.active_shape_key_index=1
    drv=k.driver_add('value').driver
    drv.type='AVERAGE'
    v=drv.variables.new()
    v.type='SINGLE_PROP'
    v.targets[0].id=control
    v.targets[0].data_path='["'+key+'"]'

def sleeve(p):
    # Section heights, inner and outer silhouettes, front/back depths, pitch.
    # A slightly tilted cross section lets the wrist meet its slanted cuff.
    guides=[
        [245,62,70,836,849,0],[248,57,75.5,825,860,0],
        [254,53,79,824,864,0],[262,51,83,821.5,868,0],
        [272,51,87.5,820,870,0],[286,52,94,820,871,0],
        [289,52.6,95.5,820.6,871,0],[293,53.5,100,821,871,0],
        [300,55,101,822,870.6,0],[308,56.5,105,823,870,0],
        [315,58,108,824,870,0],[322,61,111.5,824.7,870,0],
        [330,65,115.6,825,869,0],[345,73.5,123,826.3,869,0],
        [348,75.3,125,826,869.7,0],[352,77.8,131,825,871,0],
        [360,82.5,134,823.7,872,0],[370,88,139.8,825.8,870,0],
        [385,96,148.5,825,869,0],[395,101.7,154.2,825,868,0],
        [405,107.6,159,825,868,0],[415,115,165,824.5,867,1.4],
        [423,123,170.3,822,868.5,3.2],[432,131,177.9,821,869,6.3],
        [438,135,178.5,822,868,8.6],[443,137.6,178.7,824,866.6,9.4],
        [446.6,142,178.6,825.7,864.5,9.5],[449,148,177.8,826.5,862,9.6]]
    p=p.reshape(148,90,3)
    z=np.linspace(245.,449.,len(p))[:,None]
    a=2*np.pi*np.arange(90)[None,:]/90
    sn,cs=np.sin(a),np.cos(a)
    left,right,near,far,tilt=fit(guides,z)
    left+=1.1*bell((z-342)/14.)+.68*bell((z-395)/26.)
    right+=.68*bell((z-394.)/16.)+.96*bell((z-440.)/5.)
    # Knit gathers run diagonally, with the strongest folds at the elbow and wrist.
    mantle=bell((z-353)/12)+1.3*bell((z-431)/14)
    fold=(.39+.46*mantle)*np.sin(5*a+z*.104)+.6*mantle*np.sin(3*a-z*.16)
    fold*=smooth((z-245)/6)*smooth((449-z)/7)
    x=(left+right)/2+((right-left)/2+fold)*sn
    y=(near+far)/2-((far-near)/2+fold)*cs
    h=z-tilt*sn
    return np.stack((x,y,h),axis=-1)

def cuff(p,n,trim):
    a=2*np.pi*np.arange(n)[None,:]/n
    t=np.linspace(0,1,len(p)//n)[:,None]
    if trim:
        cx,cy,z,w,d=175.6+1.4*t,843.3-.45*t,463.6+3.*t,13.36-.32*t,16.6-.35*t
    else:
        cx,cy,z,w,d=162.5+13.6*t,844.35-1.15*t,447.5+17.*t,14.6-1.05*t,17.8-.8*t
    return np.stack((cx+w*np.sin(a),cy-d*np.cos(a),z-9.7*np.sin(a)),axis=-1)

def hand(p,name,side):
    # The underside of the hand rounds off inside the finger roots.
    if name.startswith('Hand'):
        t=np.linspace(0,1,42)[:,None]
        a=np.arange(52)[None,:]*2*np.pi/52
        x,y,z,w,d,pitch=fit([[0.,170.,843.,457.,8.,11.,6.],
                      [.25,177.6,843.,466.,8.7,13.0,6.],
                      [.54,185.5,843.,475.,10.2,16.1,6.7],
                      [.77,194.5,843.,482.5,9.3,17.9,5.9],
                      [.88,198.8,843.,485.6,7.3,17.5,4.9],
                      [.96,201.,843.,487.2,4.9,14.8,3.2],
                      [1.,201.5,843.,487.8,.6,12.9,.45]],t)
        return np.stack((x+w*np.sin(a),y-d*np.cos(a),z-pitch*np.sin(a)),axis=-1)
    if name.startswith('Thumb'):
        points=[[0,182.5,835,474,4.3],[.29,180.1,828.1,484.2,5.3],
                [.57,186.9,824.1,492.6,4.1],[.79,189.8,820.6,501.,3.25],
                [.93,192.7,818.4,505.7,2.32],[.98,193.7,818.,507.,1.3],
                [1,194.,817.8,507.4,.42]]
    else:
        j=int(name.split('| ')[1].split('.')[0])-1
        k=[3.95,1.35,1.5,1.95][j]
        y=831.+8.*j
        tip=np.array([[227.2,831.,512.1],[222.3,840.,515.1],
                      [218.6,849.,511.6],[213.8,858.,507.8]])[j]
        start=np.array([194.3+k,y,483.1-.16*k])
        def point(t,r):
            q=start+(tip-start)*t
            q[0]-=(.47+.26*j)*np.sin(t*np.pi)
            q[1]-=(j-1.5)*.9*(1.-smooth(t/.23))
            q[1]+=(j-1.5)*.48*np.sin(t*np.pi)
            q[2]+=(.3+.43*j)*np.sin(t*np.pi)
            return [t,*q,r*(.90 if j==3 else 1.)]
        points=[point(t,r) for t,r in [(0.,2.9),(.12,4.15),(.24,3.95),(.56,3.35),
                              (.78,2.74),(.91,2.32),(.96,1.93),(.988,1.20),(1.,.32)]]
    # Re-sweep the original rings in sequence, so the fingertips taper smoothly.
    def unit(v):
        return v/np.linalg.norm(v,axis=-1,keepdims=True)
    t=np.linspace(0,1,32)
    t=t+.16*t*(1.-t)
    x,y,z,r=fit(points,t)
    q=np.stack([x,y,z],axis=-1)
    tangent=unit(np.gradient(q,axis=0))
    b=unit(np.cross(tangent,[0.,1.,0.]))
    c=unit(np.cross(tangent,b))
    a=2*np.pi*np.arange(len(p)//32)[None,:,None]/(len(p)//32)
    return q[:,None,:]+r[:,None,None]*(.87*side*b[:,None,:]*np.cos(a)+c[:,None,:]*np.sin(a))

def leg(p):
    x,y,h=p.T
    # Apply the same section transform to both seams and the denim shell.
    # Observe the front knee spacing and the reference profile of the calf.
    lateral,halfwidth,depth,offset=fit([
        [465,0,0,0,0],[496,0,0,-.35,.25],[514,.4,-.35,-2.,.35],
        [534,.5,-.55,-1.1,-.6],[560,.25,-.45,.7,1.3],[588,.4,-.55,1.45,2.35],
        [612,.3,-.35,.9,1.6],[636,0,.2,0,.7],[646,.3,.45,.3,.8],
        [652,.1,.25,.6,1.1],[659,-.7,-.15,.55,.25],[669,-.55,.4,.8,.4],
        [679,-1.85,-.9,.7,-.8],[691,-.8,.2,.25,-.3],[705,0,.35,-.6,1.5],
        [726,.35,-.55,-2.1,2.35],[740,.5,-.8,-1.85,2.38],
        [762,.2,-1.,-1.4,1.35],[784,.65,-1.,-.6,.86],[810,.7,-.1,.4,.7],
        [824,.45,.2,.05,.3],[833,-.75,-.7,-.4,-.65],[839,-.32,-.6,-.4,0],
        [848,-.52,-.4,-1.15,0],[857,-.75,-.5,-.65,-.6]],h)
    center,radius,cy,d=fit([[457,39,31,832,42],[500,42,38,833,53],[555,42,34,832,41],
                              [639,38,26,835,32],[680,42,25,843,30],[728,45,27,851,33],
                              [820,42,20,853,22],[857,42,22,853,25]],h)
    x+=lateral+(x-center)*halfwidth/radius
    y+=offset+(y-cy)*depth/d
    h+=1.25*smooth((h-801.)/51.)-.57*smooth((h-853.)/3.)
    return p

def feet(p):
    x,y,h=p.T
    # Keep the laces, rubber and socks together while turning the toes slightly out.
    x+=-1.1-.5*smooth((h-865)/20)+2.55*smooth((h-909.)/28.)+.036*(840.-y)
    x-=(x-41.)*(.038*bell((h-893.)/20.)+.032*smooth((h-939.)/15.))
    y+=8.4*bell((h-890.)/17.)*smooth((847.-y)/31.)
    y+=-1.4*smooth((h-866)/28.)-2.6*smooth((h-912.)/22.)
    h-=.9*smooth((h-913.)/35.)+2.55*smooth((h-947.)/9.)*(np.abs(x-43.)/27.)**3
    h+=2.3*bell((h-884.)/14.)*smooth((845.-y)/24.)
    return p

def fit_pocket(p,panels):
    # Move the existing thread down onto the curved upper thigh, including
    # the outside corner which used to hang away from the denim in profile.
    q=p.reshape(10,8,3)
    center=q.mean(axis=1)
    x,y,h=center.T
    def on_back(surface):
        count=surface.shape[1]
        lookup=np.arange(count//4,3*count//4+1)[::-1]
        rows=surface[:,0,2]
        i=np.clip(np.searchsorted(rows,h)-1,0,len(rows)-2)
        def depth(j):
            return np.array([np.interp(u,surface[k,lookup,0],surface[k,lookup,1],
                                        left=0.,right=0.) for u,k in zip(x,j)])
        v=(h-rows[i])/(rows[i+1]-rows[i])
        return np.where((v>=0)&(v<=1),depth(i)*(1.-v)+depth(i+1)*v,0.)
    contact=np.maximum(on_back(panels[0]),on_back(panels[1]))
    assert np.min(contact)>830
    q[:,:,1]+=(contact+.26-y)[:,None]
    return p

def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    assert key not in control
    control[key]=1.
    control.id_properties_ui(key).update(min=0.,max=1.,precision=2,default=1.,description='0 为原版，1 为参考图的四肢轮廓')
    control.update_tag()
    bpy.context.view_layer.update()
    panels=(read(bpy.data.objects['Denim | hip yoke']).reshape(70,174,3),
            leg(read(bpy.data.objects['Denim | tapered leg.001'])).reshape(298,108,3))
    for idx in ('09','10','11'):
        col=next(c for c in bpy.data.collections if c.name.startswith(idx+' '))
        for ob in col.objects:
            name=ob.name
            if idx=='10' and name.startswith('Denim | hip'):continue
            p=read(ob)
            side=np.sign(p[:,0].mean())
            p[:,0]*=side
            if name.startswith('Sleeve'):p=sleeve(p)
            elif name.startswith('Cuff | knit'):p=cuff(p,92,False)
            elif name.startswith('Cuff | cotton'):p=cuff(p,60,True)
            elif idx=='09':p=hand(p,name,side)
            elif name.startswith('Pocket'):p=fit_pocket(p,panels)
            elif idx=='10':p=leg(p)
            else:p=feet(p)
            p[...,0]*=side
            install(ob,p)
    bpy.context.view_layer.update()
    if '--' in sys.argv and 'save' not in sys.argv:return
    if target.exists():raise FileExistsError(target)
    for ob in bpy.context.selected_objects:ob.select_set(False)
    control.select_set(True)
    bpy.context.view_layer.objects.active=control
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            sp=a.spaces.active
            r=sp.region_3d
            r.view_rotation=Euler((math.pi/2,0,0),'XYZ').to_quaternion()
            r.view_location=Vector((0,0,.84))
            r.view_perspective='ORTHO'
            r.view_distance=1.12*max(1.,a.width/max(1,a.height))
        elif a.type=='PROPERTIES':
            a.spaces.active.context='OBJECT'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)

if __name__=='__main__':build()
