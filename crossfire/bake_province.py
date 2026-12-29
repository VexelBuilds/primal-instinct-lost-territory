"""Freeze the outer districts into compact instance packets for the browser."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from math import cos,sin,pi,atan2,hypot
from random import Random
import numpy as np
import districts2 as p
import island
from geometry import X,Y,Z,ROOT

rng=Random(1963)
D='1d292c'
G='566467'
STEEL='a6ab9e'
W='d3d8ca'
R='ba4125'
YEL='e7af47'
WOOD='71442a'
OCEAN='1b605e'
LAMP='ffe9ad'
MEADOW='489271'
SAND='d1b58b'
ENV=[]
STENCIL=[]
ATLAS=[]
DARK='111a1c'

def label(text):
    if text not in STENCIL:STENCIL.append(text)
    return 20+STENCIL.index(text)

def soft_shadow(b):
    plate=Image.new('L',(128,128))
    pen=ImageDraw.Draw(plate)
    for q in p.TAGS.values():
        if q.building!=b.id or q.lo>b.y+.3:continue
        x=64+(q.x-b.x)*4;z=64+(q.z-b.z)*4
        pen.rectangle((x-4*q.w,z-4*q.d,x+4*q.w,z+4*q.d),fill=235)
    return np.asarray(plate.filter(ImageFilter.GaussianBlur(1.12)))

class Packet:
    def __init__(self,x,y,z,r,dim=(1.,1.,1.),room=-1):
        self.id=len(ENV)
        self.rows=[]
        self.x,self.y,self.z=x,y,z
        ENV.append((x,y,z,r,*dim,room))
        self.tag=-1
        self.lod=0

    def box(self,x,y,z,w,h,d,hexcol,m=0,rx=0,ry=0,rz=0,shape=0,tag=None,lod=None):
        mat=(Y(ry)@X(rx)@Z(rz))[:3,:3]
        color=[v/255 for v in bytes.fromhex(hexcol)]
        self.rows.append((shape,self.tag if tag is None else tag,self.lod if lod is None else lod,x,y,z,*(mat*[w,h,d]).T.flat,*color,m,rng.uniform(.95,1.04),0.))

    def cylinder(self,x,y,z,w,h,c,m=0,**kw):
        self.box(x,y,z,w,h,w,c,m,shape=1,**kw)

    def beam(self,a,b,r,c,m=0,**kw):
        x,y,z=a;u,v,w=b
        h=hypot(x-u,z-w)
        self.box((x+u)/2,(y+v)/2,(z+w)/2,r,hypot(y-v,h),r,c,m,rx=atan2(h,v-y),ry=atan2(u-x,w-z),**kw)

    def finish(self):
        ATLAS.append(np.asarray(sorted(self.rows,key=lambda row:(row[0],row[2])),'f4'))


def building(b):
    ri,i=b.region,b.id
    variant=i%5
    wall,trim,roof,construction=p.PALETTE[ri]
    w,d=b.w,b.d
    h=p.TAGS[b.roof].lo-b.y
    wood=construction=='wood' or (variant==3 and ri!=9)
    finish=5 if wood else 6 if construction=='metal' else 0
    beam='543c2b' if wood else '2d3942'
    base=b.door
    kit=Packet(b.x,b.y,b.z,15,(w,h,d),b.id)
    add,cyl,bar=kit.box,kit.cylinder,kit.beam
    add(0,-.09,0,w*2+1.1,.24,d*2+1.24,'8b6244' if wood else '777f79',5 if wood else 12)
    # Every wall, frame and neighbouring detail shares one physical tag.
    for n in (0,2,3,5,6,8,9,11,12,14,18,20,21,23,37,38):
        tag=base+n
        if tag not in p.TAGS:continue
        q=p.TAGS[tag]
        kit.tag=tag
        X0,Z0=q.x-b.x,q.z-b.z
        W0,D0=2*q.w,2*q.d
        y=(q.hi+q.lo)/2-b.y
        if n==0:
            add(0,1.224,d,2.28,2.448,.144,beam,5 if wood else 6)
            for sign in [-1,1]:
                add(sign*.56,1.28,d,1.035,2.132,.195,wall,finish)
                add(sign*.56,1.69,d, .72,.55,.239,'174451',3)
                add(sign*.56,1.38,d, .89,.07,.245,beam)
                add(sign*.56,.39,d,.88,.13,.25,trim,2)
                cyl(sign*.14,1.10,d+.149,.056,.31,STEEL,lod=1)
            add(0,1.39,d+.16,.179,.32,.088,DARK,lod=1)
            add(0,1.48,d+.21,.112,.054,.02,R,7,lod=1)
            continue
        if q.material=='glass':
            side=1 if n==8 else -1
            add(X0,1.26,0,.086,2.51,3.,'305962',3)
            add(X0,.391,0,.225,.82,3.,wall,finish)
            add(X0,.82,0,.41,.098,3.12,trim)
            for j in (-1,0,1):
                add(X0,1.69,j*1.469,.235,1.74,.093,beam,lod=1)
            add(X0,2.45,0,.38,.11,3.,beam,lod=1)
            add(X0,1.68,0,.119,.063,3.,STEEL,lod=1)
            continue
        add(X0,y,Z0,W0,q.hi-q.lo,D0,wall if n!=2 else beam,finish)
        if n in (37,38):
            add(X0,1.39,Z0,W0+.044,.16,D0+.044,trim)
            continue
        if n!=2:
            side=W0<D0
            for y0 in (.23, .95, h-.23):
                if y0<q.lo-b.y:continue
                add(X0,y0,Z0,W0+(.075 if side else .0),.178,D0+(.0 if side else .075),trim if y0>.8 else beam,lod=1 if y0<.5 else 0)
            for j in (-1,1):
                add(X0+(0 if side else j*(q.w-.058)),y,Z0+(j*(q.d-.058) if side else 0),.302,q.hi-q.lo,.302,beam,lod=1)
            if n in (3,5,21,23):
                sign=1 if Z0>0 else -1
                if abs(X0)>1.6:
                    add(X0,1.78,Z0+.13*sign,W0*.57,1.082,.126,beam)
                    add(X0,1.78,Z0+.193*sign,W0*.53,.955,.025,'28646c',3)
                    for pos in (-.267,-.133,0,.133,.267):
                        add(X0+W0*pos,1.78,Z0+.226*sign,.063,.99,.068,STEEL,lod=1)
                    add(X0,2.346,Z0+.296*sign,W0*.64,.068,.444,beam,5,rx=.168*sign,lod=1)
                if b.upper:
                    add(X0,4.81,Z0,W0*.71,1.45,.316,DARK)
                    for k in (-1,1):
                        add(X0+k*.176*W0,4.81,Z0,W0*.328,1.32,.331,'436e72',3)
                        add(X0+k*.176*W0,4.54,Z0,W0*.327,.052,.365,STEEL,lod=1)
        if n==2:
            # Legible street and unit sign over the lintel.
            for sign in (-1,1):
                add(0,2.912,d+.207*sign,4.84,.617,.094,beam,label(b.name.upper()))
            add(0,2.524,d+.224,1.82,.063,.14,LAMP,7)
            for j in (-1,1):
                add(j*1.212,1.263,d,.157,2.523,.433,beam)
                add(j*1.212,1.61,d+.238,.144,.785,.081,YEL,2,lod=1)
    kit.tag=b.roof
    add(0,h+.111,0,2*w+1.25,.238,2*d+1.22,beam,5 if wood else 6)
    rise=(.35 if wood else .14) if variant!=2 else 0.
    if rise:
        for s in (-1,1):
            add(0,h+.29+rise*(d+.86)/2,s*(d+.86)/2,2*w+1.85,.159,(d+.98)*(1+rise**2)**.5,roof,6,rx=s*atan2(rise,1))
            for k in range(7):
                add(s*(w+.02),h+.26+rise*(d+.86)*(k+.5)/7,0,.183,rise*(d+.86)/7+.01,(d+.86)*2*(1.-(k+.4)/7),wall,finish,lod=1)
            add(0,h+.278,s*(d+.854),2*w+1.96,.25,.14,trim)
        add(0,h+.296+rise*(d+.86),0,2*w+2,.139,.37,beam)
    else:
        add(0,h+.264,0,2*w+1.934,.11,2*d+1.798,roof,6)
        for s in (-1,1):
            add(0,h+.44,s*(d+.61),2*w+1.25,.34,.094,trim)
            add(s*(w+.61),h+.44,0,.094,.34,d*2+1.25,trim)
        # Antenna mast, warning beacon and two ventilation condensers.
        cyl(-3,h+2.09,0,.132,3.67,STEEL)
        cyl(-3,h+3.984,0,.227,.213,R,8)
        for j in (-1,1):
            bar((-3,h+3.52,0),(-3+j*2.8,h+.3,0),.033,STEEL,lod=1)
            add(3,h+.89,j*1.61,2.25,1.14,2.452,G,6)
            cyl(3,h+1.5,j*1.61,1.65,.157,DARK)
            for k in range(5):add(3,h+1.61,j*1.61+.266*(k-2),1.31,.042,.054,STEEL,lod=1)
    # Paired hanging ceiling lamps and fan ducts.
    for j in (-1,1):
        for k in (-1,1):
            add(j*w*.48,h-.21,k*d*.52,2.19,.151,.461,beam)
            add(j*w*.48,h-.31,k*d*.52,1.98,.053,.335,LAMP if wood else 'bdedf2',7)
            if b.upper:
                add(j*w*.48,3.,k*d*.52,1.74,.057,.318,'def4e4',7)
    for x in (-w*.66,0,w*.66):
        add(x,h-.111,0,.142,.235,d*2,beam,lod=1)
    if b.upper:
        add(-1.22,3.17,0,w*2-2.44,.197,d*2,'78807a',12)
        add(w-1.22,3.17,-d+.817,2.44,.197,1.64,'78807a',12)
        pitch=(d*2-3)/18
        for j in range(18):
            y=3.26*(j+1)/18;z=d-1.38-(j+.5)*pitch
            add(w-1.22,y-.095,z,2.36,.19,pitch+.002,beam,5)
            add(w-1.22,y,z+pitch*.5-.024,2.36,.027,.059,YEL)
            if j%3==0:
                add(w-2.31,y+.46,z,.057,.95,.057,G)
        bar((w-2.31,1.02,d-1.4),(w-2.31,4.23,-d+1.62),.093,YEL)
        kit.tag=base+36
        for j in range(9):add(w-2.46,3.71,-d+1.9+j*(2*d-3.52)/8,.046,.981,.046,G)
        add(w-2.46,4.14,.3,.084,.083,2*d-3.41,YEL)
        add(w-2.46,1.41,.3,.115,2.82,2*d-3.41,beam,6)
    # Each site has usable desk fronts, controls, racks and hanging kit.
    kit.lod=1
    for n in range(30,36):
        if base+n not in p.TAGS:continue
        q=p.TAGS[base+n];kit.tag=base+n
        x,z=q.x-b.x,q.z-b.z;floor=q.lo-b.y
        def block(dx,y,dz,a,c,f,col,m=0,**kw):add(x+dx,floor+y,z+dz,a,c,f,col,m,**kw)
        j=n%10
        if j in (0,5):
            block(0,1.12,0,1.15,2.23,1.04,beam,6)
            for s in (-1,1):
                for side in (-1,1):
                    block(s*.279,1.15,side*.535,.512,2.084,.05,G)
                    block(s*.168,1.02,side*.579,.102,.148,.06,STEEL)
                    block(s*.279,1.51,side*.566,.202,.093,.019,W,lod=1)
                    block(s*.279,1.514,side*.579,.142,.021,.012,DARK,lod=1)
                    for k in range(4):block(s*.279,1.78+.052*k,side*.562,.33,.024,.018,DARK)
        elif j in (1,4):
            if (variant==1 or ri in(3,8)) and j!=4:
                for lvl in (.47,1.38):
                    block(0,lvl,0,2.78,.133,1.24,beam)
                    block(0,lvl+.18,0,2.58,.292,1.18,SAND)
                    block(.38,lvl+.318,0,1.82,.098,1.18,roof,5)
                    block(-.98,lvl+.392,0,.487,.166,.867,W)
                for sx in (-1,1):
                    for sz in (-1,1):block(sx*1.31,.972,sz*.56,.063,1.936,.064,G)
            elif ri==2 or ri==7:
                block(0,.44,0,2.52,.78,.99,G)
                block(0,.87,0,2.72,.122,1.138,W,12)
                for k in (-1,0,1):
                    cyl(x+k*.82,floor+1.36,z,.587,.884,'397778',3)
                    cyl(x+k*.82,floor+1.862,z,.633,.17,D)
                    cyl(x+k*.82,floor+.99,z,.647,.077,'81ffc9',7)
            else:
                block(0,.886,0,2.695,.132,1.152,'7c6a49',5)
                for j0 in (-1,1):
                    block(j0, .42,0,.45,.832,.98,G,6)
                    for k in range(3):block(j0,.15+.249*k,.504,.408,.219,.065,STEEL)
                block(-.487,1.29,-.163,.967,.616,.135,DARK)
                block(-.487,1.309,-.084,.851,.506,.025,'439086',9)
                block(-.487,1.019,-.156,.103,.221,.071,G)
                block(-.487,.979,.269,.662,.061,.237,D,6)
                # Desk clutter follows the desk damage tag, including the handset cable.
                for k in range(4):
                    block(.364+.012*k,.964+.008*k,.218,.266,.008,.362,W,ry=.143*k,lod=1)
                for k in range(6):
                    block(.359,.997,.141+.031*k,.157-.012*(k%3),.002,.006,D,ry=.429,lod=1)
                cyl(x+.926,floor+1.042,z+.328,.134,.176,OCEAN,lod=1)
                cyl(x+.926,floor+1.132,z+.328,.113,.004,DARK,lod=1)
                block(-1.098,1.045,.028,.217,.191,.206,DARK,lod=1)
                for k in range(3):block(-1.098,1.019+.034*k,.136,.183,.013,.012,G,lod=1)
                for k in range(5):
                    kit.beam((x-1.09+.129*k,floor+.97,z-.19-.136*sin(k*.64)),(x-1.09+.129*(k+1),floor+.97,z-.19-.136*sin((k+1)*.64)),.007,DARK,lod=1)
                for j0 in range(5):block(.349+.125*j0,1.13,-.104,.107,.36,.294,rng.choice([W,OCEAN,'b77c45','676046']))
        elif j==2:
            block(0,.643,0,1.726,1.275,1.17,roof,6)
            for k in range(3):
                block(0,.224+.413*k,.617,1.558,.354,.091,G if k else trim)
                block(0,.235+.413*k,.693,.456,.069,.07,DARK)
            if ri in (0,6,9):
                for k in range(3):
                    block(0,1.412+.242*k,0,1.314,.219,.706,'556230',6)
                    for sign in (-1,1):block(sign*.481,1.411+.242*k,0,.108,.232,.733,D)
        else:
            block(0,.563,0,1.31,1.108,1.16,beam,6)
            for k in (-1,1):
                block(0,.59,k*.604,1.17,.984,.075,WOOD,5)
                block(0,.59,k*.685,1.411,.115,.08,'8b6038',rz=.688*k)
            block(.123,1.146,.146,.633,.069,.35,SAND)
    kit.finish()


def street(ri,cx,cz,ground,name):
    kit=Packet(cx,ground,cz,42)
    add,cyl,bar=kit.box,kit.cylinder,kit.beam
    wall,trim,roof,material=p.PALETTE[ri]
    for tag,q in p.TAGS.items():
        if not 20000+ri*100<=tag<20100+ri*100:continue
        kit.tag=tag
        x,z=q.x-cx,q.z-cz
        if q.material=='fence':
            add(x,.878,z,.037,1.57,2.89,'9b9680',4)
            add(x,1.68,z,.108,.064,2.88,G)
            add(x,.12,z,.105,.082,2.88,G,lod=1)
            add(x,.96,z-1.413,.119,1.93,.119,G)
            if abs(z)<10:
                add(x,1.05,z,.117,.376,.813,YEL,2,lod=1)
        elif q.material=='pole':
            cyl(x,4.,z,.303,8.36,WOOD,5)
            cyl(x,1.02,z,.345,.67,YEL,2)
            add(x,7.92,z,1.64,.145,.172,D)
            add(x,7.4,z,1.59,.096,.146,G)
            s=1 if z<0 else -1
            bar((x,5.64,z),(x,6.23,z+s*1.147),.119,G)
            add(x,6.21,z+s*1.27,.548,.203,.777,G)
            add(x,6.063,z+s*1.27,.472,.098,.615,'fff7bc',7)
            for k in [-1,0,1]:
                cyl(x+k*.593,8.14,z,.113,.348,STEEL,lod=1)
            if s>0:
                add(x,6.83,0,.33,.195,14.11,G)
                add(x,6.24,0,8.62,1.045,.217,roof,label(name.upper()),ry=pi/2)
                for k in (-1,1):
                    add(x,5.68,k*5.58,2.5,.322,.203,trim,2,ry=pi/2)
                    add(x,6.24,k*4.38,.268,1.16,.143,trim)
                    add(x,5.682,k*2.126,.088,.033,4.28,trim)
                    bar((x,4.3,k*7),(x,5.68,k*4.55),.128,G)
                for f in (-1,1):
                    for k in range(4):
                        def node(t):return x+f*.593,8.27-.81*sin(pi*t),z+14*t
                        bar(node(k*.25),node((k+1)*.25),.036,DARK,lod=1)
            if x<0:
                for k in range(8):
                    def node(t):return x+56*t,8.23-.889*sin(pi*t),z
                    bar(node(k*.125),node((k+1)*.125),.041,DARK,lod=1)
    kit.finish()


def bridge(tag,q):
    kit=Packet(q.x,q.hi,q.z,23)
    kit.tag=tag
    xaxis=q.w>q.d
    paved=tag<=24002
    w,d=max(q.w,q.d),min(q.w,q.d)
    def xyz(x,y,z):return (x,y,z) if xaxis else (z,y,x)
    def bar(x,y,z,a,h,b,c,m=0,**kw):
        kit.box(*xyz(x,y,z),*xyz(a,h,b),c,m,**kw)
    def diag(a,b,r,c,m=0,**kw):kit.beam(xyz(*a),xyz(*b),r,c,m,**kw)
    bar(0,-.215,0,2*w,.399,2*d,'565756' if paved else WOOD,0)
    if not paved:
        count=int(w*5)
        for n in range(count):
            bar(-w+(n+.5)*2*w/count,-.05,0,2*w/count-.015,.1,d*2+.2,WOOD if n%3 else '915d39',5)
    else:
        for n in range(-3,4):
            bar(n*4,-.012,0,1.96,.015,.115,SAND)
    for s in (-1,1):
        if paved:
            bar(0,-.012,s*(d-.68),2*w,.013,.087,W)
            for h in (.094,1.055,1.91):
                bar(0,h,s*(d-.074),2*w,.107,.14,G)
            for j in range(8):
                t=j%2
                diag((-w+3.5*j,.13+1.78*t,s*(d-.072)),(-w+3.5*(j+1),1.91-1.78*t,s*(d-.072)),.113,'933b23')
        count=8 if paved else 6
        for n in range(count+1):
            x=-w+.12+(2*w-.24)*n/count
            if paved:
                bar(x,.75,s*(d-.074),.126,2.42,.166,'ae4628')
                bar(x,1.32,s*(d-.074),.142,.56,.172,YEL,2)
                if n%2==0:
                    # Keep a clear central span and carry the piers to the bed.
                    if n!=count//2:
                        bar(x,-3.86,s*(d-.45),.85,7.28,.79,'676360',12)
                    bar(x,2.005,s*(d-.074),.172,.174,.193,'fd8734',7)
            elif n%2==0:
                kit.cylinder(*xyz(x,-.392,s*(d-.07)),.245,2.1,WOOD,5)
                kit.cylinder(*xyz(x,.56,s*(d-.07)),.27,.087,SAND)
    kit.finish()


def cavern():
    for tags in ((24100,24101,24110),(24102,24103,24111,24112)):
        cap=p.TAGS[tags[2]]
        kit=Packet(cap.x,0,cap.z,28)
        add=kit.box
        mine=cap.x<0
        for tag in tags:
            q=p.TAGS[tag];x,z,y=q.x-cap.x,q.z-cap.z,(q.hi+q.lo)/2
            kit.tag=tag
            add(x,y,z,q.w*2,q.hi-q.lo,q.d*2,'484237' if mine else '6e6959',12)
            if q.material=='roof':
                for i in range(26):
                    a=rng.uniform(-.95,.95)
                    b=rng.uniform(-.8,.8)
                    k=5.2 if mine else 3.5
                    add(q.w*a,q.hi+.48,q.d*b,rng.uniform(5,10),k*rng.uniform(.64,1.24)*(1.38-.54*abs(a)),rng.uniform(4,9),rng.choice(['665648','505442','635f50','453b34']),shape=2,ry=rng.random()*3)
            elif mine:
                for i in range(14):
                    add(rng.uniform(-12,12),11.,z*1.42,rng.uniform(2,7),rng.uniform(6,12),4.64,rng.choice(['665648','574635','635f50','453b34']),shape=2,rx=rng.uniform(-.15,.15))
                for x in [-11,-5,2,10]:
                    add(x,10.61,z*.852,.326,5.72,.45,WOOD,5)
                    add(x,11.7,z*.795,.21,.48,.25,'ff9e38',7)
                    if z<0:
                        add(x,13.26,0,.369,.433,8.95,WOOD,5)
            elif tag==24112:
                add(0,8.79,z+.713,12,.66,.135,STEEL,6)
            else:
                for i in range(10):
                    add(x*1.34,7.,rng.uniform(-10,10),6.,rng.uniform(5,10),rng.uniform(5,9),rng.choice(['645e4a','777960','51563c']),shape=2)
                add(x,6.96,11.,1.2,4.36,.23,YEL,2)
        if not mine:
            kit.tag=24111
            add(0,9.45,11.21,18,.43,.51,G,6)
            add(0,9.67,11.62,7.68,.761,.4,D,label('RESTRICTED  /  09'))
            for s in (-1,1):add(s*6.21,9.61,11.5,.421,.275,.38,R,8)
        kit.finish()


def airstrip():
    kit=Packet(-262,3.,-194,62)
    for s in (-1,1):
        for i in range(19):
            kit.cylinder(-54+i*6,.12,s*8.55,.14,.23,D)
            kit.cylinder(-54+i*6,.29,s*8.55,.158,.142,'7ed8ff',7)
        for i in range(7):
            kit.box(s*54,.106,(i-3)*2,.28,.221,.322,'dd402e',7)
    kit.cylinder(46,4,11,.149,8.,STEEL)
    for j in range(6):
        kit.cylinder(46+(.51+j)*.493,7.94-.11*j,11,1.21-.145*j,.54,W if j%2 else R,rz=1.35)
    kit.finish()


def wetlands():
    kit=Packet(-351,0.,65,29)
    for k in range(45):
        x,z=rng.choice((-1,1))*rng.uniform(2.4,16.),rng.uniform(-11.,21.)
        # Leave a clear boat lane along the jetty's west face.
        if x<0 and x>-14:x=-x
        kit.box(x,.047,z,1.23,.063,.91,'526836',shape=2)
        for j in range(6):
            u,v=x+rng.uniform(-.49,.49),z+rng.uniform(-.46,.46)
            h=rng.uniform(.65,1.87)
            dx=rng.uniform(-.12,.12)
            kit.beam((u,-.2,v),(u+dx,h,v),.057,'67632f')
            kit.cylinder(u+dx,h+.08,v,.084,.221,'69362b',lod=1)
    kit.finish()


def bake(destination=ROOT):
    for b in p.BUILDINGS:building(b)
    for i,region in enumerate(island.REGIONS):street(i,*region)
    for tag,q in p.TAGS.items():
        if q.material=='bridge':bridge(tag,q)
    cavern()
    airstrip()
    wetlands()
    assert len(STENCIL)<=64
    labels=Image.new('L',(512,4096))
    pen=ImageDraw.Draw(labels)
    try:
        font=ImageFont.truetype('/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf',46)
    except OSError:font=ImageFont.load_default(size=43)
    for i,text in enumerate(STENCIL):
        sy=64*i
        pen.rounded_rectangle((5,sy+3,506,sy+60),radius=5,outline=255,width=2)
        pen.text((256,sy+37),text,font=font,anchor='mm',fill=255)
    result=np.vstack(ATLAS)
    missing=set(i for i in p.TAGS if 10000<=i<30000).difference(result[:,1].astype(int))
    assert not missing,missing
    print(len(ENV),len(STENCIL),result.shape)
    np.savez_compressed(destination/'province.npz',env=np.array(ENV,'f'),counts=np.array(list(map(len,ATLAS)),'i'),
                        rows=result,signs=np.asarray(labels),ao=np.stack([soft_shadow(b) for b in p.BUILDINGS]))

if __name__=='__main__':bake()
