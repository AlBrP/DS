group='03   Hair | ocean bob'
def glints(x,h):
    c=sample(head,x,h)
    r,b,z=c.transpose(2,0,1)
    return sat((r-z-4)/19)*sat((r-117)/30)*sat((b-121)/22)*g((h-329)/43)
def pigment(p,a,tone=0):
    x,y,h=p.transpose(2,0,1)
    c=mix('40546d','5b8791',sat(1-(h-280)/570))
    shade=5*cos(a)-3.5*sin(a)-6*(1-sat(cos(a)))
    c+=v(shade+tone-3*sat((y-1250)/200))
    light=glints(x,h)*(1-sat((y-1175)/100))
    light+=glints(2384-x,h+7)*sat((y-1195)/100)
    side_weight=sat((abs(x-460)-145)/100)*g((y-1200)/270)
    light=light*(1-side_weight)+glints(y,h)*side_weight
    return mix(c,'a6ad91',light*.53*sat((cos(a)+.5)/1.1))
def comb(p):
    x,y,h=p.transpose(2,0,1);dx=x-460;dz=480-h
    angle=np.arctan2(abs(dx)/271,dz/328);q=(y-1107-166*(1-cos(angle)))/43
    rad=sqrt((dx/271)**2+(dz/328)**2);lim=.91+.082*clip(q,-1.9,1)+.058*mx(0,q-1)+.026*sin(angle)**2
    k=1-.935*sat((1.93-angle)*1.72)*sat((1.45-q)*1.6)*sat(1-lim/mx(.01,rad))
    x[:]=460+dx*k;h[:]=480-dz*k
    h[:]-=8*g((y-1047)/51)*sat((310-h)/90)*g(dx/210)
    y[:]+=sat((h-220)/140)*sat((535-h)/90)*sat((x-573)/38)*mx(0,1003+.82*(x-610)-y)*.94
    y[:]+=sat((h-250)/100)*sat((545-h)/75)*sat((x-573)/36)*sat((1210-y)/110)*23
    return p
def lock(name,pts,widths,axis,depth=.34,tone=0,ink=.28,N=112,S=48):
    u=t(N);a=circle(S);p=curve(pts,u);d=unit(np.gradient(p,axis=0));r=curve(widths,u,True)
    r*=1-.58*sat((u-.58)/.42)**.8
    b=unit(np.cross(axis,d));n=unit(np.cross(d,b))
    # Flatten the clumps into curved ribbons with a gently raised center.
    depth*=.73 if not name.startswith('Whorl') else 1
    z=p+v(r)*(v(sin(a))*b+v(cos(a)*depth)*n)
    x,y,h=z.transpose(2,0,1)
    if name.startswith('Bangs'):y+=.0027*(x-460)**2
    if name.startswith(('Sidelock','Clip')):
        root_shape=comb(z.copy())
        z[:]+=v(smooth((383-h)/153))*(root_shape-z)
    elif not name.startswith('Whorl'):
        comb(z)
    if name.startswith('Temple'):
        x[:]=460+(x-460)*(1-.047*g((h-558)/87))
        y[:]+=40*g((h-566)/109)*sat((1210-y)/140)
    # Clear the orbital opening in profile while keeping the front contour.
    if name.startswith(('Nape','Crown','Temple','Fringe')):
        if name.startswith('Fringe'):
            offset=30*smooth((h-407)/110)
        elif name.startswith('Temple'):
            offset=45*g((h-505)/126)-19*g((h-650)/72)
        else:
            offset=83*g((h-527)/151)
        y[:]+=offset*smooth((1260-y)/166)
    if name.startswith('Sidelock'):
        clear=48*g((h-527)/93)
        if abs(axis[0])>1:
            clear=30*g((h-542)/87) if pts[0][0]>460 else clear
        y[:]+=clear*smooth((1240-y)/156)
        x[:]=460+(x-460)*(1-.038*g((h-551)/74))
    if name.startswith(('Clip','Sidelock')):
        # Curve these locks around the underside of the hair clip.
        u_clip = sat(((x-620)*84+(459-h)*70)/(84**2+70**2))
        under = 1018+30*u_clip+5*u_clip**2
        band = g(((h-459)+.8333*(x-620))/78)*smooth((x-560)/40)
        y[:]+= .5*band*(under-y+sqrt((under-y)**2+26))
    # The lock supporting the barrette must turn back above the outer lid.
    if name.startswith('Clip'):
        y[:]+=PchipInterpolator([200,346,422,461,499,517,536,558,591,618,665],
                               [0,0,0,14,55,66,57,36,9,0,0])(clip(h,200,665))
    if name.startswith('Sidelock'):
        if abs(axis[0])>1 and pts[0][0]>460:
            y[:]+=29*g((h-513)/60)
            # Preserve the outer sweep as the inner edge clears the lashes.
            x[:]+=12*g((h-529)/80)*smooth((x-666)/57)
        else:
            y[:]+=10*g((h-513)/52)
    if name.startswith(('Fringe','Temple')):
        y[:]+=13*g((h-509)/49)*smooth((1162-y)/67)
    if name.startswith('Bangs'):
        y[:]-=20*g((h-512)/74)*smooth((abs(x-460)-85)/50) + 12*smooth((460-x-80)/40)*g((h-520)/90)
        # Keep bangs close enough to the forehead that both pupils read
        # when the head is turned. Preserve clearance over the lash meshes.
        y[:]+=53*smooth((430-x)/94)*smooth((h-296)/211)
        y[:]+=16*smooth((x-503)/68)*smooth((h-420)/93)
        limit=face(x-460,h)-15
        # Ease into the limits without creasing a lock at face contact.
        y[:]=.5*(limit+y-sqrt((limit-y)**2+38))
    grid(name,hp(z),pigment(z,a,tone),ink)
    if not name.startswith('Whorl'):
        for edge in [9,S-9]:
            path=z[16:-3,edge]
            f=np.linspace(0,1,len(path))
            radius=(.12+.55*sin(pi*f)**.55)*K
            sweep(name.replace('|','seam |'),hp(path),radius,'40566b',0,N=70,S=6)
a=circle(190);u=t(121);theta=.002+u*(1.06+1.29*sat((.76-cos(a))/.61));r=sin(mn(theta,pi/2))*(1-.24*sat((theta-1.7)/.74)**2)
p=vec(460+266*r*sin(a),1210-where(cos(a)>0,257,278)*r*cos(a),132+361*(1-cos(theta))+35*mx(theta-1.57,0))
p[:,:,2]-=76*sat((p[:,:,2]-545)/170);comb(p)
p[:,:,1]+=51*g((p[:,:,2]-520)/142)*smooth((1260-p[:,:,1])/166)
grid('Bob | foundation',hp(p),pigment(p,a,-7),0,False)
for i,ang in enumerate(np.linspace(1.25,2*pi-1.25,17)):
    d=sin(ang);e=-cos(ang);z=775+24*sin(i*4.36)+13*cos(i*2.34);dx=36*cos(i*3.17);f=18*sin(i*2.55)
    def pol(r,h,k=0):return [460+d*r-e*k,1210+e*r+d*k,h]
    lock('Nape | tuft %02d'%i,[pol(160,344),pol(240,490),pol(237,614,7),pol(211+f,z-65,dx*.22),pol(189+f,z,dx)],[21,51,52,33,.18],[d,e,0],.44,-6,.3)
for i,ang in enumerate(np.linspace(1.12,2*pi-1.12,13)):
    d=sin(ang);e=-cos(ang);mid=abs(i-6);z=671+30*cos(i*2.59)+42*e;dx=48*cos(i*2.72)
    lock('Crown | petal %02d'%i,[pol(3,142),pol(120,173,7),pol(222,271,9),pol(272,409),pol(274,544,dx*.16),pol(253,z-55,dx*.53),pol(205,z,dx)],[5,48,68,71,65,36,.16],[d,e,0],.33,0,.3)
for s in [-1,1]:
    def temple(pts,r,angle,tone=0,depth=.49):lock('Temple | layered sweep',[(460+s*x,y,h) for x,y,h in pts],r,[s*angle,-1,0],depth,tone)
    def sidetrack(pts, widths, tilt, depth, tone):
        lock('Sidelock | curved frame',[(460+s*x,y,h) for x,y,h in pts],
             widths,[s*tilt,-1,0],depth,tone,.3)
    offset=-14 if s<0 else 8
    sidetrack([(59,1097,208),(159,1060,322),(193,1055,426),(206,1098+offset,509),
               (196,1100+offset,560),(178,1096+offset*.65,612),(129,1047,648)],
              [5,37,48,48,45,34,.18],.87,.57,3)
    sidetrack([(110,1121,232),(186,1099,356),(226,1108,490),(212,1113,595),
               (184,1096,677),(124,1063,724)],[6,42,55,63,40,.14],.83,.54,1)
    sidetrack([(139,1116,240),(212,1091,336),(249,1072,418),(254,1102,518),
               (243,1160,617),(221,1168,696)],[3,35,42,49,34,.15],1.24,.53,-1)
    if s>0:
        # Support the barrette and bridge the gap to the hair at the temple.
        lock('Clip | backing lock',[(559,1093,208),(642,1052,320),(676,1056,429),
             (683,1082,496),(673,1110,558),(639,1119,616),(602,1085,657)],
             [3,36,48,44,34,18,.07],[1.33,-1,0],.67,1,.3)
    temple([(5,1154,145),(122,1156,177),(222,1188,279),(279,1239,419),(284,1272,534),(251,1324,679),(258,1334,751)],[7,47,53,37,28,16,.2],2,-5)
    temple([(29,1160,166),(136,1151,241),(224,1172,411),(242,1191,593),(211,1182,741),(129,1105,857)],[13,50,64,61,41,.14],1.12,-3)
    temple([(68,1116,205),(182,1102,334),(222,1115,507),(211,1154,653),(184,1150,752),(127,1092,800)],[11,53,53,46,24,.22],.68,-1)
    temple([(23,1100,186),(143,1077,249),(214,1088,388),(233,1099,548),(204,1126,659),(130,1102,724)],[10,51,62,51,36,.15],.64,1)
    temple([(79,1069,214),(166,1036,296),(206,1030,421),(203,1050,523),(182,1092,604),(118,1050,651)],[8,45,53,43,29,.2],.46,2)
    temple([(38,1045,188),(132,1030,266),(200,1059,398),(233,1115,531),(202,1124,649),(139,1092,720)],[5,42,37,37,30,.1],.46,3)
    temple([(94,1114,201),(187,1100,264),(245,1131,409),(252,1150,577),(237,1183,729),(204,1190,821)],[9,33,42,35,21,.15],.91,-3)
    temple([(101,1174,161),(210,1234,257),(270,1300,402),(291,1391,541),(314,1454,598)],[4,41,35,20,.18],1.76,-3)
    temple([(132,1214,194),(229,1309,301),(282,1398,458),(312,1469,536)],[6,31,15,.1],1.46,-4)
    if s<0:temple([(114,1179,170),(199,1205,257),(266,1274,349),(308,1316,378),(361,1345,387)],[3,27,20,12,.12],.5)
    temple([(35,1142,142),(107,1117,146),(192,1136,214),(241,1163,301),(276,1173,401),(285,1192,517)],[4,37,42,34,19,.18],.78,1)

group='04   Hair | fringe & accessories'
for pts,r,tone in [
    ([(399,1059,196),(318,975,280),(276,920,392),(284,930,469),(320,968,528)],[8,53,47,22,.1],-3),
    ([(441,1061,188),(373,967,252),(339,921,358),(322,914,446),(331,936,506)],[8,45,39,21,.16],1),
    ([(443,1054,183),(397,986,240),(368,939,351),(362,950,438),(380,983,492)],[5,39,31,15,.11],2),
    ([(486,1068,177),(548,981,237),(591,962,349),(613,988,449),(630,1035,518)],[9,55,55,30,.11],0),
    ([(466,1061,182),(513,963,251),(541,916,348),(564,930,437),(607,976,512)],[5,46,42,27,.2],2),
    ([(467,1055,182),(482,962,241),(490,930,329),(501,952,411),(506,980,500)],[5,36,34,17,.2],-2),
    ([(446,1066,179),(414,974,251),(394,937,370),(410,960,486),(429,979,543),(417,986,575)],[6,37,43,30,13,.14],-2),
    ([(457,1067,181),(429,969,250),(422,940,365),(439,968,481),(462,976,549),(477,982,575)],[7,52,54,45,23,.15],-1),
    ([(459,1063,180),(441,980,231),(436,930,312),(449,947,403),(480,965,490),(507,997,527)],[5,37,43,38,24,.15],2)]:
    lock('Bangs | tapered ribbon',pts,r,[0,-1,0],.46,tone,.34,112,56)
lock('Fringe | temple veil',[(528,1042,237),(583,1014,316),(617,1024,396),(628,1060,465),(646,1094,532)],[4,39,46,31,.2],[.45,-1,0],.58,1,.37)
u=t(176)*2-1;a=circle(64);th=1.526*u
def spow(x,k):return np.sign(x)*abs(x)**k
q=spow(cos(a),.43);w=spow(sin(a),.42);x=460+(269+12*q+4*w-19*abs(u)**6)*sin(th);h=480-(304+26*q+4*w)*cos(th);y=1107+166*(1-cos(th))+q*43-w*3
c=mix('a59eaa','f2eeeb',sat(1.04-.88*abs(u)**2+.1*w+.03*q));grid('Alice band | porcelain satin',hp(vec(x,y,h)),c,.51)
lock('Whorl | single crest',[(461,1150,154),(454,1136,96),(419,1087,58),(356,1026,48),(277,966,78),(218,925,137),(204,917,202),(228,940,248)],[2,10,15,16,15,12,10,.3],[.55,-1,0],.76,2,.48)
u=t(58);a=circle(32);q=spow(cos(a),.32);w=spow(sin(a),.34)
p=vec(620+84*u+7.7*q+3*w,1005+30*u+5*u**2+5*q-4*w,459-70*u+12*q)
grid('Barrette | honey enamel',hp(p),mix('c78127','ffd874',sat(.84+.1*w-.22*q+.1*sin(pi*u))),.62)

group='05   Fins | scalloped ears'
for s in [-1,1]:
    u=t(98);a=circle(56);p=curve([(460+s*x,y,h) for x,y,h in [(207,1216,523),(255,1259,548),(306,1311,584),(357,1372,610),(375,1412,625)]],u)
    r=curve([72,87,54,23,.9],u,True);p=p+vec(s*11*sin(a)*r/70,-r*.58*sin(a),r*cos(a))
    c=mix('293b52','37627a',sat(.5+.38*u+.17*cos(a*3)+.14*sin(a)))
    grid('Fin | midnight blue',hp(p),c,.59)
    for j in range(8):
        f=j/7;h=639-11*f**1.5
        oval('Fin | pearl scallop',hp([460+s*(243+99*f),1247+124*f,h]),np.array([15,25,13-3*f])*K,'ded9dc',.28)
