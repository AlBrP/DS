def knitmask(r,b,z):return (r>31)&(r<68)&(z-r>13)&(z-r<42)&(b-r>2)
def jeansmask(r,b,z):return (r>80)&(r<176)&(z-r>6)&(z-r<41)&(b-r>2)
def paint3(boxes,mask,offset):
    fr,si,ba=[field(body,box,mask,.31) for box in boxes]
    def paint(p,a):
        x,y,h=p.transpose(2,0,1);u=sat((h-450)/170)
        return mix(mix(fr(x+374,h),ba(1302-x,h+offset),sat(.5-.91*cos(a))),si(y,h+offset*.7),sin(a)**4)
    return paint
knitpaint=paint3([(180,229,565,479),(757,230,890,474),(1106,230,1500,477)],knitmask,1)
def knit(p,a):return knitpaint(p,a)+v(1.7*cos(6*a+p[:,:,2]*.044)+.8*sin(43*a))
def ribs(p,a):return knit(p,a)+v(2.6*cos(a*42))
group='06   Uniform | merino'
top=[[231,0,837,30,26],[236,0,837,45,29],[246,0,836,73,36],[259,0,833,75,41],[279,0,829,69,49],[307,0,823,64,54],[323,0,822,61,53],[360,0,823,55,50],[378,0,823,60,51],[387,0,822,59,51],[413,0,823,72,57],[424,0,824,69,53],[435,0,825,67,50]]
def drape(p,a,h):
    x,y,z=p.transpose(2,0,1);d=.76*sin(7*a+h*.051)+.53*sin(13*a-h*.047)+2.25*sin(h*.265+1.6*sin(3*a))*g((h-407)/24)
    return vec(x+d*sin(a),y-d*cos(a),z+(28*mx(0,cos(a))**2+4*mn(0,cos(a))**2)*sat((265-h)/34)-6*sin(a)**2*sat((h-405)/28))
form('Sweater | soft folds',top,knit,.78,178,180,drape)
form('Waist | knit rib',[[429,0,825,68,54],[436,0,825,69,54],[451,0,825,73,54],[453,0,825,73,54]],lambda p,a:knit(p,a)+v(2.3*sin(92*a)),.55,27,224,lambda p,a,h:p+vec(.3*sin(92*a),0,-10*sin(a)**2-3*mx(0,-cos(a))))
def collarline(p,a,h):return p+vec(0,-10*mx(0,cos(a)),(29*mx(0,cos(a))**2+6*mn(0,cos(a))**2))
form('V rib | neckline',[[229,0,837,34,32],[231,0,837,36,33],[240,0,836,45,37],[241,0,836,45,37]],ribs,.49,20,152,collarline)
group='07   Uniform | cotton'
def cotton(p,a):return mix('ada7b2','fffaf4',sat(.64+.17*cos(a)+.12*sin(5*a+p[:,:,2]*.092)))
form('Oxford | collar stand',[[220,0,842,20,21],[224,0,842,21,22],[232,0,840,25,26],[241,0,836,32,31],[251,0,832,32,33],[260,0,831,30,33]],cotton,.54,52,96,lambda p,a,h:p+vec(0,0,(10+6*g(sin(a)/.24))*mx(cos(a),0)**3*sat((255-h)/32)))
for s in [-1,1]:
    u=t(46);a=circle(40);q=spow(cos(a),.27);w=spow(sin(a),.38)
    x=curve([17,18,18,20,23],u)+curve([1,9,13,7,.25],u,True)*q
    y=curve([836,820,807,798,789],u)+q*(3+3*(1-u))+1.35*w
    h=curve([220,228,238,248,260],u)+q*curve([0,-3,-6,-2,0],u)
    grid('Oxford | pointed collar',vec(s*x,y,h),mix('b6afb6','f9f4ef',sat(.53-.15*q-.13*w+.33*u)),.51)
    sweep('Oxford | placket',[(s*1.0,814,233),(s*3,805,241),(s*1,799,248),(s*.5,794,257)],[.14,.48,.34,.13],'a59899',N=27)
group='08   Uniform | shirttails'
form('Oxford | split hem',[[427,0,826,64,48],[448,0,828,69,53],[456,0,829,73,57],[474,0,830,74,60]],cotton,.6,44,152,lambda p,a,h:p+vec(0,0,-23*sin(a)**2*sat((h-445)/29)-21*g(sin(a)/.102)*mx(0,cos(a))*sat((h-445)/29)-4*mx(0,-cos(a))))
for s in [-1,1]:
    group='09   Sleeves & hands'
    def sleeve(p,a,h):
        x,y,z=p.transpose(2,0,1);d=(.74+1.65*g((z-432)/16)+.85*g((z-355)/13))*sin(6*a+z*.115)+1.2*sin(3*a-z*.16)*g((z-425)/22)
        return vec(s*(x+d*sin(a)),y-d*cos(a),z-12*sin(a)*sat((z-390)/38))
    form('Sleeve | gathered',[[245,66,840,3,7],[250,70,840,10,14],[262,73,841,13,21],[288,80,843,16,24],[295,84,844,17,25],[317,90,846,17,24],[344,105,848,18,24],[353,109,848,22,25],[365,114,848,21,23],[395,132,845,22,23],[419,149,842,20,23],[429,155,841,22,25],[440,158,841,21,22],[449,159,841,16,17]],knit,.74,148,90,sleeve)
    def cuff(p,a,h):return p*vec(s,1,1)+vec(0,0,-9.6*sin(a))
    form('Cuff | knit rib',[[447,159,841,16,18],[450,161,841,16,18],[465,174,841,13,17]],lambda p,a:knit(p,a)+v(3.1*cos(28*a)),.58,28,92,cuff)
    form('Cuff | cotton piping',[[464,173,841,12.9,17],[468,175,841,12.7,16.3]],cotton,.44,12,60,cuff)
    def hand(p):return mix('bb8984','f3dbcc',sat(.75+.25*cos(circle(p.shape[1]))-.14*sin(p[:,:,2]*.13)))
    form('Hand | palm',[[458,170,841,8,11],[469,178,841,9,14],[481,188,841,10.6,17],[490,197,841,8,16],[494,199,841,6,14]],lambda p,a:hand(p),.45,42,52,lambda p,a,h:p*vec(s,1,1)+vec(0,0,-6*sin(a)))
    for j in range(4):
        y=828.5+j*8.15;x=195+1.52*j;z=[512,516,513,507][j];end=[220,224,228,229][j]
        sweep('Finger | '+str(j+1),[(s*x,y,484),(s*(x+6),y,492),(s*(end-7),y+j*.61,z-5),(s*(end-1),y+j*.9,z-1),(s*end,y+j*.91,z)],[4.3,4,3.05,2,.56],hand,.31,N=32,S=16)
    sweep('Thumb',[(s*181,831,475),(s*181,825,486),(s*190,822,497),(s*192,820,506),(s*193,820,508)],[5.3,5.1,3.8,2.4,.74],hand,.42,S=18)

group='10   Jeans | washed blue'
wash=paint3([(291,447,457,858),(776,453,895,866),(1219,450,1385,864)],jeansmask,7)
def denim(p,a):
    x,y,h=p.transpose(2,0,1);return wash(p,a)+v(1.6*sin(62*a+h*.36)+1.25*cos(5*a+h*.042)+1.25*sin(2.1*h+3*a))
form('Denim | hip yoke',[[438,0,830,65,46],[456,0,832,72,52],[480,0,833,78,56],[492,0,833,79,54],[500,0,833,71,51],[505,0,832,32,44],[506,0,833,6,24]],denim,.61,70,174)
for s in [-1,1]:
    def fit(p,a,h):
        x,y,z=p.transpose(2,0,1);d=.49*sin(5*a+h*.038)+(.86*sin(h*.31+1.6*sin(3*a))+.49*sin(9*a+h*.15))*(g((h-667)/29)+g((h-838)/20))
        return vec(s*(x+d*sin(a)),y-d*cos(a),z-3*sin(a)**2*sat((h-820)/35))
    leg=[[457,39,832,31,42],[478,40,833,36,52],[499,42,833,38,53],[514,42,833,38,49],[555,42,832,34,41],[608,40,831,28,34],[639,38,835,26,32],[649,38,835,26,31],[664,39,838,25,31],[677,42,842,25,30],[694,44,846,24,30],[728,45,851,27,33],[751,45,852,26,31],[790,43,853,22,25],[821,42,853,20,22],[833,42,853,21.5,24],[846,42,853,21,24],[855,42,853,22,25]]
    form('Denim | tapered leg',leg,denim,.66,298,108,fit)
    form('Denim | stitched hem',[[847,42,853,21.8,24.5],[854,42,853,22.4,25.3],[856,42,853,22,25]],lambda p,a:denim(p,a)+v(2*cos(28*a)),.4,16,104,fit)
    for k in [-1,1]:
        pts=[(s*(x+k*w),y,h) for h,x,y,w,d in leg[2:]]
        sweep('Denim | inseam' if k<0 else 'Denim | outer seam',pts,.56,'717786',.06,N=192,S=8)
    for k in [0,1]:
        pts=[]
        for x,h in [(22+k,467+k),(63-k,464+k),(64-k,492-k),(45,504-k),(25+k,495-k),(22+k,467+k)]:
            pts.append([s*x,834+56*sqrt(mx(.1,1-((x-40)/57)**2)),h])
        # Short segments keep the topstitch corners sharp.
        for a1,b1 in zip(pts,pts[1:]):sweep('Pocket | back stitch',[a1,b1],.34,'7f7b7f',N=10,S=8)
    group='11   Sneakers | lagoon & maize'
    form('Socks | ivory rib',[[847,s*41,853,14,17],[861,s*41,853,13,16],[893,s*41,850,14,19],[911,s*41,844,17,24]],lambda p,a:cotton(p,a)+v(2.5*cos(24*a)),.46,40,78)
    def last(p,a,h):
        x,y,z=p.transpose(2,0,1);return vec(s*(41+(x-41)*(1+.085*cos(a))-.044*(y-846)),y,z-.85*cos(2*a))
    def canvas(p,a):return mix('345364','67939a',sat(.64+.17*cos(a)+.1*cos(4*a)+.08*sin(.17*p[:,:,2])))
    form('Sneaker | vulcanised sole',[[935,41,819,25,63],[939,41,819,26.5,65],[951,41,819,26,65],[956,41,819,24,62]],lambda p,a:mix('b6aba6','f9f0e2',sat(.74+.17*cos(3*a)+.075*sin(p[:,:,2]))),.62,28,116,last)
    form('Sneaker | foxing tape',[[935,41,819,25.8,64],[937,41,819,26.6,65],[940,41,819,26.55,65]],cotton,.29,10,116,last)
    form('Sneaker | canvas',[[884,41,851,17,22],[890,41,847,20,29],[901,41,842,22,36],[909,41,832,23,47],[918,41,821,24,58],[926,41,819,25,63],[938,41,819,25.2,63]],canvas,.57,68,112,last)
    oval('Sneaker | tongue',[s*42,817,893],[12,9,19],'567f89',.49)
    for k in [-1,1]:
        def lace(pts):return [(s*(43+k*x),y,h) for x,y,h in pts]
        sweep('Sneaker | piping',lace([(12,813,887),(15,804,902),(17,791,913),(20,781,935)]),.72,'334f64',.11)
        sweep('Laces | bow',lace([(0,802,892),(10,803,891),(20,804,898),(18,804,904),(9,803,899),(0,802,892)]),1.33,'eab35c',.23,N=44)
        sweep('Laces | aglet',lace([(0,800,892),(3,797,899),(9,790,906),(11,782,914)]),1.1,'efbd6e',.16)
        for i in range(4):
            h=893+i*5.4;y=806-i*6.6
            sweep('Laces | cross',lace([(11,y,h),(0,y-6,h+2.9),(-11,y-6,h+5.4)]),1.16,'e6b35f',.16,N=18)
    oval('Laces | knot',[s*43,799,892],[3,2,2.6],'f3c26c',.23)
    group='10   Jeans | washed blue'
