"""Build the profile and temple adjustment on FaceSizeHem with Blender 4.3.2, -- save."""
from pathlib import Path
import bpy,sys,math
import numpy as np
from mathutils import Euler,Vector
base=Path(__file__).resolve().parents[1]
source=base.parent/'FaceSizeHem'/'DS_Girl_FaceSizeHem.blend'
target=base/'DS_Girl_FaceSizeBridge.blend'
nose='山根内收'
temple='两侧鬓发贴合'
unit = .0018*.233
axes = np.array([unit,unit,-unit])
origin = np.array([0.,-1210*unit,742*.0018+766*unit])
head = bpy.data.objects['Head | cheek planes & nose']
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


def bridge():
    basis,p=read(head)
    x,y,h=p.reshape(340,320,3).transpose(2,0,1)
    # Fit the sagittal section, with zero displacement on the tip, brows and lids.
    z=h[:,0]
    target_y=curve([448,461,472,485,504,522,536,546,555,565,573,579,585,591,596],
                   [1011.2,1006.8,1005.3,1006.2,1008.6,1010.2,1009.9,1008.7,1005.5,999.3,991.7,983.5,971.5,956.,951.],z)
    dy=np.maximum(target_y-y[:,0],0.)*ease((z-458)/17)*ease((593.5-z)/10)
    u=np.abs(x)
    mask=np.exp(-(u/32.)**2.44)*ease((42.-u)/15.)*ease((1060-y)/31.)
    move=np.zeros_like(p)
    move[:,1]=(mask*dy[:,None]).ravel()
    install(head,basis,move,nose)

def comb(p,kind):
    x,y,h=p.T
    a=np.abs(x)
    # The outer clumps used to flare out underneath the band and turn in abruptly.
    # Keep their root, the tips near the cheek and the eye opening intact.
    t=[180,240,285,320,350,380,412,444,473,502,535,570,615,680]
    dx=curve(t,[0,0,0,4,19,31,33,32,30,27,19,10,1,0],h)
    dy=curve(t,[0,0,2,10,26,36,38,36,24,5,-8,-8,0,0],h)
    mask=ease((h-238)/62)*ease((625-h)/62)
    inward=dx*ease((a-145.)/121.)*mask
    retreat=dy*(.48+.52*ease((a-121.)/100.))*mask
    if kind=='outer':
        inward*=1.11
        # Round off the change in slope at the barrette and blend down to the fins.
        h0=[250,290,310,330,350,370,390,410,430,450,470,490,510,530,550,570,590,610,635]
        dleft=[0,0,1,3.5,6.2,4.1,.5,-2.1,-3.6,-4.9,-6.4,-7.6,-10.1,-10.6,-9.6,-7.,-3.,0,0]
        dright=[0,0,1,3.5,6.2,4.4,1.,-.8,-1.2,-.3,.6,1.6,1.,.9,.8,.6,.2,0,0]
        inward+=curve(h0,dright if x.mean()>0 else dleft,h)*ease((a-148.)/81.)*mask
        retreat*=1.06
    elif kind=='middle':
        inward*=.87
        retreat*=.75
    elif kind=='inner':
        inward*=.65
        retreat*=.73
    elif kind=='clip':
        inward*=.85
        retreat+=9.*np.exp(-((h-445)/65.)**2)*mask
    elif kind=='fringe':
        inward*=.43
        retreat*=.58
    elif kind=='bang':
        inward*=.45
        retreat*=.63*ease((a-86)/80)
    elif kind=='tip':
        inward*=0
        retreat=ease((h-419.)/92.)*(11.5-11.5*ease((h-540)/21.))
    elif kind=='tip2':
        inward*=0
        retreat=ease((h-412.)/108.)*(13.5+1.25*ease((h-525)/20.)-3.48*ease((h-555)/10.))
    delta=np.zeros_like(p)
    delta[:,0]=-np.sign(x)*inward
    delta[:,1]=retreat
    if kind in ('inner','clip','fringe','bang'):
        xx=x+delta[:,0]
        t=((xx-147.)*75.+(458.-h)*60.)/9225.
        b=((xx-147.)*60.-(458.-h)*75.)/96.
        support=ease((t+.5)/.4)*ease((1.23-t)/.5)*np.exp(-(b/62.)**2)
        delta[:,1]-=support*(21.-17.*ease((t-.10)/.57)+4.6*np.exp(-((t-.24)/.16)**2))
    return delta


def smooth_ribbon(p,kind):
    # Unfold the compressed cross sections under the pin. Preserve the
    # silhouette of each section and track the linework along its edges.
    r=p.reshape(112,-1,3)
    i=np.arange(112)[:,None]
    a=np.arange(r.shape[1])[None,:]*2*np.pi/r.shape[1]
    center=r.mean(axis=1,keepdims=True)
    if kind=='bang':
        x,y,h=r.transpose(2,0,1)
        width=(x.max(1,keepdims=True)-x.min(1,keepdims=True))*.5
        side=(y*np.sin(a)).mean(1,keepdims=True)*2.
        weight=ease((i-73)/12)
        root=ease((7.-i)/5.)
        y+=weight*(center[:,:,1]+side*np.sin(a)-.188*width*np.cos(a)-y)
        for u,k in ((x,0),(y,1),(h,2)):
            u+=root*(center[:,:,k]-(.52*width*np.cos(a) if k==1 else width*np.sin(a) if k==0 else 0.)-u)
        h+=ease((i-104)/6)*(center[:,:,2]-h)
    else:
        f=ease((18.-i)/9.) if kind=='clip' else ease((13.-i)/9.)
        radius=np.abs(r[:,:,0]-center[:,:,0]).max(1,keepdims=True)
        for j in range(3):
            new=center[:,:,j]
            if j==0:new=new-radius*np.sin(a)
            if j==1:new=new-radius*(.55*np.cos(a)+(.95 if kind=='clip' else .48)*np.sin(a))
            r[:,:,j]+=f*(new-r[:,:,j])
    return p

def locks():
    def ob(n,i):
        return bpy.data.objects[n+('.%03d'%i if i else '')]
    def change(name,i,kind):
        label=ob(name,i)
        basis,p=read(label)
        shift=comb(p,kind)
        main=p+shift
        if kind in ('clip','fringe') or (kind=='bang' and i==3):
            smooth_ribbon(main,kind)
        extra=(main-p-shift).reshape(112,-1,3)
        control=nose if kind.startswith('tip') else temple
        install(label,basis,main-p,control)
        for j in range(2):
            line=ob(name.replace(' |',' seam |'),i*2+j)
            basis,q=read(line)
            edge=extra[16:-3,9 if not j else -9]
            offset=curve(np.linspace(0.,1.,len(edge)),edge,np.linspace(0.,1.,70))
            install(line,basis,comb(q,kind)+np.repeat(offset,6,axis=0),control)
    for i in range(6):
        change('Sidelock | curved frame',i,['inner','middle','outer'][i%3])
    change('Clip | backing lock',0,'clip')
    change('Fringe | temple veil',0,'fringe')
    for i in (0,3):
        change('Bangs | tapered ribbon',i,'bang')
    change('Bangs | tapered ribbon',6,'tip')
    change('Bangs | tapered ribbon',7,'tip2')
    bar=bpy.data.objects['Barrette | honey enamel']
    basis,p=read(bar)
    x,y,h=p.T
    # Reposition the clip along the sloping new surface.
    t=np.linspace(0,1,58).repeat(32)
    delta=np.zeros_like(p)
    delta[:,0]=-13.-9.*t
    delta[:,1]=9.4+19.6*t+25.*t*t
    delta[:,2]=-1.+10.*t
    install(bar,basis,delta,temple)

def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    bpy.context.view_layer.update()
    for name,desc in [(nose,'收低山根并衔接鼻梁前的两束刘海，保持鼻尖和嘴唇的位置。'),
                      (temple,'收顺发卡附近及对侧的发束，发卡和描边随动。')]:
        assert name not in head
        head[name]=1.
        head.id_properties_ui(name).update(min=0.,max=1.,default=1.,precision=2,description=desc)
    head.update_tag()
    bridge()
    locks()
    head.update_tag()
    bpy.context.view_layer.update()
    if '--' not in sys.argv or 'save' not in sys.argv:return
    if target.exists():raise FileExistsError(target)
    for ob in bpy.context.selected_objects:ob.select_set(False)
    bpy.context.view_layer.objects.active=head
    head.select_set(True)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            reg=area.spaces.active.region_3d
            reg.view_rotation=Euler((math.pi/2,0,math.radians(68)),'XYZ').to_quaternion()
            reg.view_location=Vector((0,-.018,1.462))
            reg.view_perspective='ORTHO'
            reg.view_distance=.343*max(1.,area.width/max(1,area.height))
        elif area.type=='PROPERTIES':
            area.spaces.active.context='OBJECT'
    assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)

if __name__=='__main__':build()
