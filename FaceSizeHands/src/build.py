"""Blender 4.3.2, run in background on DS_Girl_FaceSizeLimbs.blend with -- save."""
from pathlib import Path
import bpy,bmesh,math,sys
from math import sin,cos,pi,exp,sqrt
from mathutils import Vector
import numpy as np

folder=Path(__file__).resolve().parents[1]
source=folder.parent/'FaceSizeLimbs'/'DS_Girl_FaceSizeLimbs.blend'
target=folder/'DS_Girl_FaceSizeHands.blend'
prop='四肢轮廓'
control=bpy.data.objects['Sweater | soft folds']
def smooth(x):
    x=min(1.,max(0.,x))
    return x*x*(3-2*x)
def bell(x):return exp(-x*x)

def topology():
    # Local units along the hand, across the knuckles, and towards the back.
    coords=[]; faces=[]; tone=[]
    def add(t,w,d,shade):
        coords.append((t,w,d));tone.append(shade)
        return len(coords)-1
    def link(a,b):
        assert len(a)==len(b)
        for i in range(len(a)):
            faces.append((a[i-1],a[i],b[i],b[i-1]))
    def cap(r):
        # Fill a round tip with a regular square grid, curved by subdivision.
        n=len(r)//4
        grid={}
        for i in range(n+1):
            grid[i,0]=r[i]; grid[n,i]=r[n+i]
            grid[n-i,n]=r[2*n+i]; grid[0,n-i]=r[(3*n+i)%len(r)]
        for i in range(1,n):
            for j in range(1,n):
                u=i/n;v=j/n
                ids=[grid[0,j],grid[n,j],grid[i,0],grid[i,n]]
                weights=[(1-u)/2,u/2,(1-v)/2,v/2]
                pos=np.dot(weights,[coords[a] for a in ids])
                pos[0]+=(.115 if n==4 else .10 if n==6 else -1.8)*sin(pi*u)*sin(pi*v)
                grid[i,j]=add(*pos,np.dot(weights,[tone[a] for a in ids]))
        for i in range(n):
            for j in range(n):
                faces.append((grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1]))
    # 40 perimeter edges. Four dorsal arcs and four palmar arcs, joined
    # by a single, shared row of vertices at each interdigital fold.
    bands=[(-13.,11.7,9.9),(-7.,12.7,10.5),(0.,13.25,10.6),
           (4.,13.6,10.57),(7.,14.3,10.3),(10.,15.05,9.95),
           (14.,15.8,9.55),(18.,16.45,8.98),(22.,16.84,8.33),
           (25.5,17.12,7.55),(28.4,17.15,6.65),(31.4,17.08,5.6)]
    rings=[]
    for row,(s,width,depth) in enumerate(bands):
        r={}
        bend=smooth((s-9)/22)
        for j in range(-19,21):
            if 3<row<9 and -5<j<1: continue
            k=abs(j)
            u=(k-10)/10
            a=k*pi/20
            w0=-cos(a)
            w1=np.interp(k,[0,1,2,6,10,14,18,19,20],[-1,-.98,-.923,-.477,.036,.534,.939,.984,1])
            w=width*((1-bend)*w0+bend*w1)
            edge=np.interp(k,[0,1,2,3,4,6,8,10,12,14,16,17,18,19,20],
                           [0,.51,.76,.94,1.,.96,1.,.965,.99,.94,.92,.87,.71,.44,0])
            profile=sin(a)*(1-bend)+bend*edge
            side=1 if j>=0 else -1
            tilt=bend*(.48-.145*w-1.12*(w/17.)**2)
            d=tilt+profile*depth*side*(1-.13*bend*(j<0))
            d+=.56*bell((s-19.)/8.)-.32
            t=s+bend*np.interp(k,[0,4,6,8,10,12,14,16,20],[-.55,.32,1.,1.05,.76,.26,-.62,-1.64,-3.3])
            if row==11 and k in (6,10,14):d-=side*1.15
            pigment=.75+.18*profile*side+.025*cos(a)-.305*bell((s+1)/4.4)
            pigment-=.07*bend*bell((s-26)/4.5)*sin(k*pi/4)**4
            r[j%40]=add(t,w,d,pigment)
        if row:
            for j in range(-19,21):
                if 3<row<=9 and -5<j<=1:continue
                faces.append((rings[-1][(j-1)%40],rings[-1][j%40],r[j%40],r[(j-1)%40]))
        rings.append(r)
    cap([rings[0][i] for i in range(40)])
    # Three U-shaped webs. Each side of a web belongs to a different finger.
    last=rings[-1]
    webs={}
    for j in [6,10,14]:
        t,w,d=coords[last[j]]
        z=coords[last[-j%40]][2]
        webs[j]=[last[j]]+[add(t+1.4*sin(q*pi),w,d*(1-q)+z*q,.77-.22*q-.09*sin(q*pi))
                              for q in (.25,.5,.75)]+[last[-j%40]]
    # Fingertips in the front and profile drawing coordinates.
    tips=[(227.6,830.4,512.0),(222.9,839.45,515.35),
          (218.4,847.85,511.8),(213.9,858.5,507.85)]
    for f in range(4):
        j=4+f*4
        start=[last[(j+i)%40] for i in range(-2,3)]
        start+=(webs[j+2] if f<3 else [last[i] for i in (18,19,20,21,22)])[1:-1]
        start+=[last[(-j+i)%40] for i in range(-2,3)]
        start+=(webs[j-2][::-1] if f>0 else [last[i%40] for i in (-2,-1,0,1,2)])[1:-1]
        prev=start[-2:]+start[:-2]
        w0=[-12.58,-3.72,4.88,12.87][f]
        d0=[2.1,1.17,-.15,-1.75][f]
        t0=[31.9,32.55,31.65,30.08][f]
        x,y,h=tips[f]
        end=(x-177+h-466)/sqrt(2)
        d1=(x-177-h+466)/sqrt(2)
        # Knuckle, proximal shaft, PIP, middle phalanx, DIP and fingertip pad.
        for v,rad in [(.125,4.13),(.26,3.52),(.405,3.2),(.475,3.26),(.54,3.14),(.67,2.86),(.753,2.78),(.815,2.56),(.88,2.29),(.934,1.88),(.974,1.32),(.996,.68),(1.,.34)]:
            t=t0+(end-t0)*v
            w=w0+(y-843-w0)*v+[-.55,-.15,.11,.54][f]*sin(v*pi)
            d=d0+(d1-d0)*v+[-1.,.12,.2,.27][f]*sin(v*pi)+.33*sin(2*pi*v)
            radius=rad*[1.035,1.,.95,.866][f]
            r=[]
            for m in range(16):
                a=m*pi/8
                q=sin(a)
                pigment=.764+.176*q-.039*cos(a)-.083*(f!=0)*(1-q)
                pigment-=.1*bell((v-.125)/.15)*(1-q*q)+.048*bell((v-.47)/.1)
                pigment+=.052*bell((v-.86)/.074)*max(q,0)**6-.12*smooth((v-.93)/.07)
                r.append(add(t+.33*q*smooth((v-.75)/.19)*(1-smooth((v-.95)/.05)),
                             w-radius*cos(a),d+.54*smooth((v-.85)/.15)+radius*q*(1.15-.26*smooth((v-.1)/.48)),pigment))
            link(prev,r);prev=r
        cap(prev)
    # The thumb grows from a 6x6 opening crossing the thenar pad and the side.
    loop=[(3,-2),(3,-3),(3,-4),(3,-5)]
    loop+=[(i,-5) for i in range(4,10)]+[(9,j) for j in range(-4,2)]
    loop+=[(i,1) for i in range(8,2,-1)]+[(3,0),(3,-1)]
    prev=[rings[i][j%40] for i,j in loop]
    # length, transverse and dorsal center, section radius and opposition
    for t,w,d,r,tilt,spread in [
        (16.,-15.35,-8.16,6.0,1.22,9.25),(22.6,-18.04,-10.85,4.92,.94,6.24),
        (26.6,-19.74,-12.44,4.22,.52,4.65),(30.,-20.9,-13.4,3.74,.28,3.9),
        (33.4,-21.97,-14.62,3.49,.35,3.64),(36.6,-22.95,-15.65,2.87,.45,3.16),
        (39.6,-24.23,-16.86,2.38,.54,2.49),(41.1,-25.51,-17.42,1.68,.69,1.83),
        (41.85,-26.39,-17.62,.93,.81,1.04),(42.14,-26.8,-17.72,.46,.81,.5)]:
        ring=[]
        for m in range(24):
            a=m*pi/12
            along=spread*cos(a)
            side=r*sin(a)
            off=-along*cos(tilt)
            ring.append(add(t-along*sin(tilt),w+.75*side+.66144*off,d-.66144*side+.75*off,
                       .746-.13*sin(a)+.102*cos(a)-.048*bell((t-33)/2.)-.108*smooth((t-38)/4)))
        link(prev,ring);prev=ring
    cap(prev)
    adj=[set() for p in coords]
    for face in faces:
        for i,u in enumerate(face):adj[u].update((face[i-1],face[(i+1)%4]))
    coords=np.array(coords)
    for _ in range(3):
        nxt=coords.copy()
        for i,(t,w,d) in enumerate(coords):
            if -2<t<30 and w<-5 and d<6:
                nxt[i]+=.42*(np.mean(coords[list(adj[i])],axis=0)-coords[i])
        coords=nxt
    return np.array(coords),faces,np.array(tone)

def build():
    assert bpy.app.background and Path(bpy.data.filepath).samefile(source)
    assert control[prop]==1
    local,faces,tone=topology()
    t,w,d=local.T
    pts=np.stack([177.+(t+d)/sqrt(2),843.+w,466.+(t-d)/sqrt(2)],axis=1)
    rgb=np.array([187,137,132])+tone[:,None]*[56,82,72]
    for suffix,sign in [('',-1),('.001',1)]:
        palm=bpy.data.objects['Hand | palm'+suffix]
        for name in ['Thumb']+['Finger | '+str(i+1) for i in range(4)]:
            bpy.data.objects.remove(bpy.data.objects[name+suffix],do_unlink=True)
        mat=list(palm.data.materials)
        mesh=bpy.data.meshes.new('Hand | continuous quads'+suffix)
        scale=np.array([sign*.0018,.0018,-.0018])
        xyz=(pts-[0,840,957])*scale-palm.location[:]
        old=xyz+np.array([-2.,-2.,1.5])*scale
        mesh.from_pydata(old.tolist(),[],faces)
        bm=bmesh.new();bm.from_mesh(mesh)
        assert all(v.is_manifold for v in bm.verts)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        assert all(e.is_contiguous for e in bm.edges)
        bm.to_mesh(mesh);bm.free()
        palm.data=mesh
        for m in mat:mesh.materials.append(m)
        colors=mesh.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
        colors.data.foreach_set('color_srgb',np.column_stack((rgb/255,np.ones(len(rgb)))).astype('f').ravel())
        mesh.color_attributes.active_color_index=0
        mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
        mesh.update()
        palm.shape_key_add(name='Basis',from_mix=False)
        key=palm.shape_key_add(name=prop,from_mix=False)
        key.data.foreach_set('co',xyz.astype('f').ravel())
        key.value=1.
        drv=key.driver_add('value').driver
        drv.type='AVERAGE'
        v=drv.variables.new();v.type='SINGLE_PROP'
        v.targets[0].id=control;v.targets[0].data_path='["'+prop+'"]'
        ink=palm.modifiers[0];ink.thickness=.00068
        sub=palm.modifiers.new('Hand | smooth surface','SUBSURF')
        sub.levels=2;sub.render_levels=2
        palm.modifiers.move(1,0)
        palm.active_shape_key_index=1
    control.update_tag();bpy.context.view_layer.update()
    if '--' not in sys.argv or 'save' not in sys.argv:return
    if target.exists():raise FileExistsError(target)
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False,copy=True)
if __name__=='__main__':build()
