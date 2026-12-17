from pathlib import Path
import json
import numpy as np
from numpy import sin,cos,pi,abs,exp,sqrt,clip,maximum as mx,minimum as mn,where
from PIL import Image
from scipy.interpolate import PchipInterpolator,CubicSpline
from scipy.ndimage import map_coordinates, distance_transform_edt
import cv2

root=Path(__file__).resolve().parents[1]
def image(key):return np.asarray(Image.open(root/'ref'/(key+'.png')).convert('RGB'),dtype='f')
head,body,shoe=map(image,['portrait','turnaround','sneakers'])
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
def grid(name,p,c,ink=.65,cap=True,loop=True):
    m,n=p.shape[:2];a=np.arange(m*n).reshape(m,n)[:-1];b=np.roll(a,-1,1);f=vec(a,b,b+n,a+n)
    if not loop:f=f[:,:-1]
    f=f.reshape(-1,4)
    if cap:
        j=np.arange(1,n//2);q=vec(j-1,j,n-1-j,n-j);f=np.vstack((f,q[:,::-1],q+(m-1)*n))
        if name.startswith(('Sweater','V rib','Oxford | collar','Oxford | split','Waist | knit')):f=f[:(m-1)*n]
    xyz=(p.reshape(-1,3)-[0,840,957])*[scale,scale,-scale]
    if cap:
        a,b,d,e=(xyz-xyz.mean(0))[f].transpose(1,0,2)
        if (a*np.cross(b-e,d)).sum()<0:f=f[:,::-1]
    if callable(c):c=c(p)
    c=np.broadcast_to(col(c),p.shape).reshape(-1,3)
    assert np.isfinite(xyz).all() and np.isfinite(c).all(),name
    file='%03d.npz'%len(pieces);pieces.append([file,group,name,ink,m,n,loop])
    np.savez(root/'cache'/file,p=xyz.astype('f'),f=f.astype('i'),c=clip(c+.5,0,255).astype('uint8'))
def form(name,rows,c,ink=.66,N=72,S=96,shape=None):
    a=circle(S);h=rows[0][0]+(rows[-1][0]-rows[0][0])*t(N);x,y,w,d=profile(rows,h);p=vec(x+w*sin(a),y-d*cos(a),h)
    if shape:p=shape(p,a,h)
    grid(name,p,c(p,a) if callable(c) else c,ink)
def sweep(name,points,r,c,ink=0,axis=None,flat=1,N=32,S=12):
    u=t(N);a=circle(S);p=curve(points,u);d=unit(np.gradient(p,axis=0))
    if axis is None:axis=np.eye(3)[np.argmin(np.max(abs(d),axis=(0,1)))]
    b=unit(np.cross(d,axis));k=unit(np.cross(d,b));rad=curve(r,u,True) if np.ndim(r) else r
    grid(name,p+v(rad)*(v(cos(a))*b+v(sin(a)*flat)*k),c,ink)
def oval(name,center,r,c,ink=0):
    a=circle(28);b=(t(20)-.5)*(pi-.006)
    grid(name,center+vec(r[0]*cos(b)*sin(a),-r[1]*cos(b)*cos(a),r[2]*sin(b)),c,ink)

# Portrait coordinates retain the full resolution of the head turnaround.
K=.233
def hp(p):return (np.asarray(p)-[460,1210,766])*K+[0,840,215]
group='01   Face & neck'
def skull(h):return profile([[154,2,1209,1211,0],[185,100,1090,1340,0],[280,196,1010,1430,0],[405,222,1008,1464,0],[488,212,1003,1453,0],[540,200,1002,1440,2],[572,193,993,1425,16],[596,186,983,1405,48],[610,182,978,1390,39],[629,176,971,1378,22],[651,165,962,1362,4],[662,158,958,1340,0],[674,151,967,1320,0],[682,145,976,1300,0],[697,133,978,1280,0],[717,110,989,1252,0],[737,67,999,1180,0],[751,33,1005,1115,0],[759,8,1013,1048,0],[761,.5,1021,1023,0]],h)
def face(x,h):
    w,f,b,n=skull(h);k=sqrt(mx(0,1-(x/w)**2))
    y=f+(b-f)*.5*(1-k)*(1-.32*k)-n*g(x/25)
    # Recess the inner eye socket while keeping the nose bridge in front.
    orbit=sin(pi*sat(abs(x)/196))**1.15
    y+=22*orbit*g((h-533)/64)-7*g((abs(x)-111)/61)*g((h-613)/47)
    y+=2*g((h-682)/13)*g(x/38)-2*g((h-719)/27)*g(x/45)
    return y
def skin(r,b,z):return (r>183)&(r-b>8)&(r-z>12)&(r-b<68)&(b-z<37)
complexion=field(head,(270,372,648,766),skin,.52)
profilepaint=field(head,(933,390,1164,755),skin,.6)
a=circle(320);h=154+607*t(340);w,f,b,n=skull(h);x=w*sin(a);y=where(cos(a)>0,face(x,h),b-(b-f)*.5*(1+cos(a)))
y+=78*g((h-344)/80)*sat((480-h)/80)*mx(0,cos(a))+68*sat((x-110)/48)*sat((500-h)/60)*sat((h-270)/70)*mx(0,cos(a))
c=mix(complexion(460+x,h),profilepaint(y,h-6),sat((.69-cos(a))*2));c=mix(c,'ce9e95',sat((.22-cos(a))*1.8)*.5)
c=mix('527283',c,sat((h-378-84*sat((abs(x)-124)/36))/36))
grid('Head | cheek planes & nose',hp(vec(x+460,y,h)),c,.66)
form('Neck',[[191,0,842,18,19],[213,0,842,16.6,17],[231,0,841,17,18],[247,0,839,22,19]],lambda p,a:mix('a07a81','e2b8ae',sat((p[:,:,2]-211+10*abs(sin(a)))/17)),.52)
group='02   Eyes & expression'
for s in [-1,1]:
    def line(name,pts,r,c,depth=2):
        sweep(name,[hp([460+s*i,float(face(s*i,j))-depth,j]) for i,j in pts],np.array(r)*K,c,N=46)
    q=t(156).T;u=t(90);xx=40+137*q;top=536-33*sin(q*pi)**.66-17*q;bot=536+47*sin(q*pi)**.62+7*q
    hh=top+(bot-top)*u;xx=xx+0*hh
    yy=face(xx,hh)-1.8-4.2*sin(pi*u)*sin(pi*q)
    c=sample(head,460+s*xx,hh)
    # Keep the iris, lid wash and reflected light on the curved eye surface.
    grid('Eye | tidepool '+str(s),hp(vec(460+s*xx,yy,hh)),c,0,False,False)
    line('Brow',[(46,449),(70,442),(109,446),(151,460),(185,475)],[.2,3.3,3.7,2,.1],'565252',3)
    line('Lid fold',[(51,504),(75,492),(104,490),(133,496),(154,505)],[.1,1.7,1.35,.92,.04],'986f71',3)
    line('Upper lashes',[(42,538),(60,518),(99,510),(136,511),(164,519),(177,528),(166,557),(158,570)],[.2,4,7.7,9.2,10,6.3,3,.05],'362d34',8)
    line('Wing',[(151,514),(177,516),(190,509)],[6,4.2,.1],'3e3239',8)
    line('Lash flick',[(158,523),(183,530),(205,522)],[7,4.2,.1],'41343b',8)
    line('Lower lashes',[(66,577),(96,582),(128,581),(148,572)],[.1,1,1.3,.05],'856765',4)
    for i in range(3):line('Silk lash',[(126+i*10,513),(135+i*10,504),(141+i*10,495-i)],[3.2,1.7,.06],'453539',7)
    for i in range(3):line('Flush',[(91+i*21,603+i),(88+i*24,622+i*3)],[1.7,.6],'e7a698',1.6)
line('Mouth',[(-22,690),(-12,687),(0,686),(11,687),(19,690)],[.38,1.6,.95,1.58,.25],'704f4b',2)
line('Nose',[(-4,620),(-3,626),(-3,631)],[.4,1.2,.1],'ae786f',1.6)
for key in ['hair','apparel','tail']:
    file=root/'src'/(key+'.py')
    if file.exists():exec(compile(file.read_bytes(),str(file),'exec'))
(root/'cache'/'parts.json').write_text(json.dumps(pieces));print(len(pieces),'parts',sum(m*n for _,_,_,_,m,n,_ in pieces),'vertices')
