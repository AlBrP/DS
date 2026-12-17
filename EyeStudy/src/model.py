"""Generate only the five head collections for the independent face study."""
from pathlib import Path
import json
import numpy as np
from numpy import sin,cos,pi,abs,exp,sqrt,clip,maximum as mx,minimum as mn,where
from PIL import Image
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy.ndimage import map_coordinates, distance_transform_edt
import cv2

import sys
root=Path(__file__).resolve().parent
references=Path(sys.argv[2]) if len(sys.argv)>2 else root.parents[1]/'ref'
cache=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'cache'
cache.mkdir(parents=True,exist_ok=True)
def image(key):return np.asarray(Image.open(references/(key+'.png')).convert('RGB'),dtype='f')
head=image('portrait')
def col(c):return np.array(list(bytes.fromhex(c)),float) if isinstance(c,str) else np.asarray(c)
def v(x):return np.asarray(x)[...,None]
def vec(*x):return np.stack(np.broadcast_arrays(*x),axis=-1)
def unit(x):return x/mx(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)
def mix(a,b,w):return col(a)+(col(b)-col(a))*v(w)
def sat(x):return clip(x,0,1)
def g(x):return exp(-x*x)
def t(n):return np.linspace(0,1,n)[:,None]
def circle(n):return np.arange(n)[None,:]*(2*pi/n)
def curve(pts,u,soft=False):return (PchipInterpolator if soft else CubicSpline)(np.linspace(0,1,len(pts)),pts)(u)
def profile(rows,h):
    q=np.array(rows);return np.moveaxis(PchipInterpolator(q[:,0],q[:,1:])(clip(h,q[0,0],q[-1,0])),-1,0)
def sample(im,x,h):return vec(*(map_coordinates(ch,np.broadcast_arrays(h-.5,x-.5),order=1,mode='nearest') for ch in im.transpose(2,0,1)))
def field(im,box,mask,blur=.28):
    x0,h0,x1,h1=box;src=im[h0:h1,x0:x1];ok=mask(*src.transpose(2,0,1));assert ok.any(),box
    fixed=src[tuple(distance_transform_edt(~ok,return_distances=False,return_indices=True))]
    for sig in [12,6,3,1.5]:fixed[~ok]=cv2.GaussianBlur(fixed,(0,0),sig)[~ok]
    fixed=cv2.GaussianBlur(fixed,(0,0),blur)
    return lambda x,h:sample(fixed,x-x0,h-h0)

pieces=[]
scale=.0018
def grid(name,p,c,ink=.65,cap=True,loop=True,retraction=None):
    m,n=p.shape[:2];a=np.arange(m*n).reshape(m,n)[:-1];b=np.roll(a,-1,1);f=vec(a,b,b+n,a+n)
    if not loop:f=f[:,:-1]
    f=f.reshape(-1,4)
    if cap:
        j=np.arange(1,n//2);q=vec(j-1,j,n-1-j,n-j);f=np.vstack((f,q[:,::-1],q+(m-1)*n))
    xyz=(p.reshape(-1,3)-[0,840,957])*[scale,scale,-scale]
    if cap:
        a,b,d,e=(xyz-xyz.mean(0))[f].transpose(1,0,2)
        if (a*np.cross(b-e,d)).sum()<0:f=f[:,::-1]
    if callable(c):c=c(p)
    c=np.broadcast_to(col(c),p.shape).reshape(-1,3)
    assert np.isfinite(xyz).all() and np.isfinite(c).all(),name
    file='%03d.npz'%len(pieces);pieces.append([file,group,name,ink,m,n,loop])
    extra={}
    if retraction is not None:
        extra['depth']=(retraction.reshape(-1)*K*scale).astype('f')
        assert extra['depth'].shape==(len(xyz),)
    np.savez(cache/file,p=xyz.astype('f'),f=f.astype('i'),c=clip(c+.5,0,255).astype('uint8'),**extra)
def form(name,rows,c,ink=.66,N=72,S=96,shape=None):
    a=circle(S);h=rows[0][0]+(rows[-1][0]-rows[0][0])*t(N);x,y,w,d=profile(rows,h);p=vec(x+w*sin(a),y-d*cos(a),h)
    if shape:p=shape(p,a,h)
    grid(name,p,c(p,a) if callable(c) else c,ink)
def sweep(name,points,r,c,ink=0,axis=None,flat=1,N=32,S=12,retraction=None):
    u=t(N);a=circle(S);p=curve(points,u);d=unit(np.gradient(p,axis=0))
    if axis is None:axis=np.eye(3)[np.argmin(np.max(abs(d),axis=(0,1)))]
    b=unit(np.cross(d,axis));k=unit(np.cross(d,b));rad=curve(r,u,True) if np.ndim(r) else r
    grid(name,p+v(rad)*(v(cos(a))*b+v(sin(a)*flat)*k),c,ink,retraction=retraction)
def oval(name,center,r,c,ink=0):
    a=circle(28);b=(t(20)-.5)*(pi-.006)
    grid(name,center+vec(r[0]*cos(b)*sin(a),-r[1]*cos(b)*cos(a),r[2]*sin(b)),c,ink)

# Portrait coordinates retain the full resolution of the head turnaround.
K=.233
def hp(p):return (np.asarray(p)-[460,1210,766])*K+[0,840,215]
group='01   Face & neck'
# The cheek baseline has no lip notches. The last column is the separate,
# narrow midline silhouette in the side drawing, in portrait coordinates.
def skull(h):
    return profile([
        [154,2,1209,1211,1209], [185,100,1090,1340,1090],
        [280,196,1010,1430,1010], [405,222,1008,1464,1008],
        [488,212,1005,1453,1003], [540,200,1001,1440,1001],
        [562,195,996,1430,990], [580,191,991,1418,969],
        [596,186,987,1405,936], [610,182,986,1394,940],
        [631,176,986,1372,951], [649,168,985,1350,958],
        [660,161,984,1333,959], [671,154,984,1316,965],
        [683,144,984,1295,975], [696,131,985,1266,978],
        [717,103,990,1215,988], [737,62,998,1154,998],
        [751,34,1005,1094,1005], [759,17,1013,1050,1013],
        [763,.5,1026,1027,1026]],h)

def smooth(v):
    v=sat(v)
    return v*v*(3-2*v)

# Radial stations in the turnaround, measured from the facial midline.
stations=[0,25,48,70,96,125,140,158,174,186,210]
cheek_transition=PchipInterpolator(stations,
                                    [1003,1022,1042,1048,1054,1062,1067,1077,1089,1116,1190])
# Control the depth along the iris independently of the high cheek.
# A shallow slope across the iris turns more steeply at the outer canthus.
socket=PchipInterpolator(stations,
                        [1003,1023,1042,1048,1056.5,1067,1073,1090,1107.5,1124,1190])
# Profile displacement measured in original portrait pixels. Keep the
# eye line and chin supported when reducing the projection at the lips.
setback=PchipInterpolator(
    [154,490,541,560,579,596,615,638,659,681,698,719,740,755,761],
    [0,0,-2,-1,7,15,17,19,22,23,22,19.5,17,16,16])
def depth_weight(x,h,w):
    return 1-.65*mn((x/w)**2,1)*(1-smooth((h-727)/33))
def retract(h):
    # Fade the editable correction above the cheek, leaving the eyes fixed.
    return setback(h)*smooth((h-583)/46)
def face(x,h):
    w,f,b,center=skull(h)
    r=abs(x)
    k=sqrt(mx(0,1-(x/w)**2))
    y=f+(b-f)*.5*(1-k)*(1-.32*k)
    # Preserve the lips on the midline and let them fade across the cheeks.
    radius=36+13*smooth((h-544)/52)+3*smooth((h-615)/38)
    y+=(center-f)*g(x/radius)
    # Set the oblique jaw independently from the front and profile limits.
    # The 3/4 section rolls inward below the cheekbone, with the mouth
    # centerline and the width at each horizontal ring kept separate.
    roll=smooth((h-648)/70)*smooth((761-h)/47)
    rim=mn(r/w,1.)
    y+=roll*13*(rim/.72)**2*(k/.694)**2
    # Fade into the previous cheek contour before the blush and mouth.
    orbit_mix=smooth((h-451)/47)*smooth((602-h)/44)
    boundary=smooth((1-r/w)/.124)*smooth((h-439)/65)
    height_offset=.081*(h-534)+2.8*g((h-586)/20)
    cheek_weight=smooth(r/(52+56*smooth((h-546)/47)))*boundary
    cheek_weight*=smooth((647-h)/93)
    cheek=y+(cheek_transition(r)+height_offset-y)*cheek_weight
    cheek-=11*g((h-583)/56)*g((r-159)/38)*smooth((w-r)/21)
    weight=smooth(r/(52+56*smooth((h-557)/44)))*boundary*smooth((628-h)/67)
    orbit=socket(r)+height_offset
    y+=(orbit-y)*weight
    # Round the lower eyelid into the cheek, with no extra ring at the lip.
    y-=9*g((h-593)/47)*g((r-157)/38)*smooth((w-r)/21)
    y=cheek+(y-cheek)*orbit_mix
    y+=setback(h)*depth_weight(x,h,w)
    return y
def skin(r,b,z):return (r>183)&(r-b>8)&(r-z>12)&(r-b<68)&(b-z<37)
complexion=field(head,(270,372,648,766),skin,.52)
profilepaint=field(head,(933,390,1164,755),skin,.6)
a=circle(320);h=154+609*t(340);w,f,b,n=skull(h);x=w*sin(a)
# Shift the whole tip by the same depth to keep the chin cap closed.
tip = smooth((h-727)/33)
back = b-(b-f)*.5*(1+cos(a))+setback(h)*(tip+.35*(1-tip)*(1+cos(a))**2)
y=where(cos(a)>0,face(x,h),back)
# Tuck the inner turn of the jaw below the visible hair.
y-=18*smooth((h-639)/68)*smooth((758-h)/43)*g((cos(a)+.15)/.36)
y+=78*g((h-344)/80)*sat((480-h)/80)*mx(0,cos(a))+68*sat((x-110)/48)*sat((500-h)/60)*sat((h-270)/70)*mx(0,cos(a))
c=mix(complexion(460+x,h),profilepaint(y,h-6),sat((.69-cos(a))*2));c=mix(c,'ce9e95',sat((.22-cos(a))*1.8)*.5)
# Leave the exposed temple and the cheek clean of sampled hair shadows.
wash=mix('f1d7ca','edb8ac',.77*g((abs(x)-108)/66)*g((h-610)/35))
wash=mix(wash,'ce968f',smooth((.59-cos(a))/.56)*.64)
clean=smooth((h-540-23*smooth((abs(x)-50)/31))/22)*smooth((733-h)/42)*smooth((cos(a)-.03)/.22)
c=mix(c,wash,clean*(.23+.77*smooth((abs(x)-14)/40)))
c=mix(c,wash,.82*smooth((abs(x)-138)/29)*smooth((h-489)/55)*smooth((cos(a)-.05)/.24))
c=mix(c,wash,.89*smooth((h-645)/37)*smooth((cos(a)+.22)/.61))
c=mix('527283',c,smooth((h-378-34*smooth((abs(x)-110)/50))/40))
change = retract(h)*where(cos(a)>0,depth_weight(x,h,w),tip+.35*(1-tip)*(1+cos(a))**2)
grid('Head | cheek planes & nose',hp(vec(x+460,y,h)),c,.66,retraction=change)
form('Neck',[[191,0,842,18,19],[213,0,842,16.6,17],[231,0,841,17,18],[247,0,839,22,19]],lambda p,a:mix('a07a81','e2b8ae',sat((p[:,:,2]-211+10*abs(sin(a)))/17)),.52)
group='02   Eyes & expression'
for s in [-1,1]:
    def line(name,pts,r,c,depth=2):
        uv=t(60)[:,0]
        path=curve(pts,uv)
        xx,hh=path.T
        dz=curve(depth,uv,True) if np.ndim(depth) else depth
        xyz=hp(vec(460+s*xx,face(s*xx,hh)-dz,hh))
        delta=None
        if name in {'Mouth','Nose','Flush'}:
            correction = retract(hh)*depth_weight(xx,hh,skull(hh)[0])
            delta=np.repeat(correction,12)
        sweep(name,xyz,np.array(r)*K,c,N=len(xyz),retraction=delta)
    q=t(156).T;u=t(90);xx=42+134*q
    top=PchipInterpolator([42,60,99,136,161,176],[533,518,510,511,519,528])(xx)
    bot=PchipInterpolator([42,53,70,84,103,131,158,172,176],
                          [533,554,573,580,582,579,566,543,528])(xx)
    hh=top-.12+(bot-top+.24)*u;xx=xx+0*hh
    yy=face(xx,hh)-1.65-2.2*sin(pi*u)*sin(pi*q)
    c=sample(head,460+s*xx,hh)
    # Both eye drawings contain a different lock of the foreground fringe.
    # Use the unobscured corner of the other eye only inside that lock.
    other=sample(head,460-s*xx,hh)
    if s>0:
        c=mix(c,other,smooth((92-xx)/6)*smooth((552-hh)/9))
    else:
        c=mix(c,other,smooth((xx-119)/6)*smooth((531-hh)/7))
    c=mix(c,complexion(460+s*xx,hh),smooth((u-.963)/.037)*.72)
    # Restore small iris highlights lost in interpolation.
    c=mix(c,'323239',.62*smooth((1.10-((xx-102)/7)**2-((hh-539)/10)**2)/.53))
    glint=107 if s>0 else 95
    c=mix(c,'fffefc',.99*smooth((1.05-((xx-glint)/3.25)**2-((hh-536.5)/3.25)**2)/.42))
    # Keep the iris, lid wash and reflected light on the curved eye surface.
    grid('Eye | tidepool '+str(s),hp(vec(460+s*xx,yy,hh)),c,0,False,False)
    line('Brow',[(35,449),(60,442),(104,446),(143,457),(163,465)],[.2,3.3,3.7,2,.1],'565252',[.7,1.7,2,1.6,1])
    line('Lid fold',[(51,504),(75,492),(104,490),(133,496),(154,505)],[.1,1.7,1.35,.92,.04],'986f71',3)
    line('Upper lashes',[(42,528),(60,518),(99,510),(136,511),(161,517),(176,524),(166,550),(158,567)],[.2,3.2,5.1,6.6,6.9,4.1,1.85,.05],'3b3135',[13,10,9,8,7,6,4,2])
    for j in range(2):
        line('Lash | curl',[(108,512),(103,509-j*5),(97,507-j*10)],
             [3.2,1.9,.06],'41343b',[8,23+j*2,41+j*4])
    line('Wing',[(151,514),(173,515),(183,510)],[4.2,2.6,.1],'3e3239',8)
    line('Lash flick',[(158,523),(179,528),(189,524)],[5.1,3,.1],'41343b',8)
    line('Lower lashes',[(78,579),(103,582),(132,579),(152,571)],[.1,.8,1.24,.05],'97716e',2.5)
    for i in range(3):line('Silk lash',[(126+i*10,513),(135+i*10,504),(141+i*10,495-i)],[3.2,1.7,.06],'453539',7)
    for i in range(3):line('Flush',[(94+i*20,604+i),(91+i*22,622+i*2)],[1.5,.75],'e9a99e',.38)
line('Mouth',[(-20,684),(-11,682),(0,681),(11,681.5),(20,683)],[.32,1.19,.47,1.43,.24],'704f4b',[.8,2.1,3,2.1,.8])
line('Nose',[(-2,615),(-1,621),(-2,628)],[.28,1.05,.1],'ae786f',.9)
file=root/'hair.py'
exec(compile(file.read_bytes(),str(file),'exec'))
(cache/'parts.json').write_text(json.dumps(pieces));print(len(pieces),'parts',sum(m*n for _,_,_,_,m,n,_ in pieces),'vertices')
