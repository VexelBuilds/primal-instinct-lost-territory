"""Instanced field equipment, visible damage and animated debris."""
_cachePaint=((.29,.36,.17),(.1,.26,.4),(.68,.15,.083),(.65,.39,.13),(.32,.27,.2),(.39,.46,.43))
_iron=(.15,.18,.17)
_steel=(.43,.47,.46)
_amber=(.9,.48,.087)
_pine=(.44,.27,.125)
_bark=(.23,.18,.1)
_sea=(.24,.76,.81)
_rubblePaint=dict(tree=_bark,wood=_pine,furniture=(.33,.25,.19),metal=_steel,door=(.27,.32,.26),glass=(.59,.75,.79),fence=_iron,roof=(.34,.36,.36),pole=_iron)
_salProg=ctx.program(vertex_shader=shader('district_v'),fragment_shader=shader('district_f'))
_salBuf=ctx.buffer(reserve=8192*18*4,dynamic=True)
_salGeo=ctx.vertex_array(_salProg,[(islandPrimitives[0],'3f 3f','p','n'),(_salBuf,'3f 3f 3f 3f 3f 3f/i','at','ex','ey','ez','paint','data')])
def drawSalvage(g,vp,cam,t,fl,mirror):
    if mirror:return
    rows=[]
    X,Z=float(cam[0]),float(cam[2])
    def box(x,y,z,w,h,d,col,mat=0,yaw=0.,pitch=0.,roll=0.):
        a,b=cos(yaw),sin(yaw)
        c,e=cos(pitch),sin(pitch)
        j,k=cos(roll),sin(roll)
        rows.append((x,y,z,w*(a*j+b*e*k),w*c*k,w*(-b*j+a*e*k),h*(-a*k+b*e*j),h*c*j,h*(b*k+a*e*j),d*b*c,-d*e,d*a*c,*col,mat,1.,0.))
    for i,(x,z,y,kind) in enumerate(g.crates):
        ds=(X-x)**2+(Z-z)**2
        if ds>42**2:continue
        col=_cachePaint[kind]
        opened=i in g.cache_open
        h=1.34 if kind==1 else .58
        box(x,y+h*.5,z,1.32,h,.75,col)
        box(x,y+h,z,1.34,.04,.77,_iron)
        box(x,y+.062,z,1.37,.12,.79,_iron)
        if opened:
            a=ease(t-g.cache_open[i],0,.45)*1.84
            box(x,y+h+.066+.375*sin(a),z-.37+.375*cos(a),1.36,.13,.78,col,pitch=-a)
            box(x,y+h+.03,z,1.18,.045,.62,(.036,.044,.038))
        else:
            box(x,y+h+.097,z,1.36,.13,.78,col)
            box(x,y+h+.165,z,.39,.025,.19,_amber,7)
            if kind==2:
                for w,d in ((.28,.073),(.073,.28)):box(x,y+.35,z+.382,w,d,.021,(.91,.94,.85))
        for a in (-.487,.487):
            box(x+a,y+h*.5,z,.093,h,.795,_iron)
            box(x+a,y+h-.1,z+.411,.13,.159,.06,_steel)
            if not opened:
                box(x+a,y+h-.114,z+.445,.075,.039,.021,_amber,8)
                box(x+a,y+h+.101,z,.095,.145,.81,_iron)
        if ds<14**2:
            box(x,y+h-.086,z+.399,.36,.055,.096,_steel)
            for a in (-.17,.17):box(x+a,y+h-.098,z+.392,.05,.128,.085,_iron)
            for a in (-.685,.685):box(x+a,y+h*.63,z,.04,.12,.32,_iron)
    for x,z,y,kind in g.nests:
        if abs(x-X)+abs(z-Z)>36:continue
        for j in range(22):
            a=2.4*j
            r=.91+.14*sin(12.5*a)
            box(x+r*sin(a),y+.11+j*.008,z+r*cos(a),.71,.13,.19,_pine if j%2 else _bark,5,a,.2*sin(a))
        for j in range(5):
            a=j*2.42
            for layer,r in enumerate((.19,.23,.20,.14)):
                box(x+.45*sin(a),y+.11+layer*.088,z+.45*cos(a),r,.119,r,(.69,.665,.49),yaw=a)
    for tag in g.doors:
        if tag in g.ruined or tag not in g.gone:continue
        p=districts2.TAGS[tag]
        if abs(X-p.x)+abs(Z-p.z)>68:continue
        x,z,a=g.door_pose(tag)
        box(x,p.lo+1.22,z,p.w*2,2.44,.11,(.22,.31,.29),6,a)
        box(x+.85*cos(a),p.lo+1.18,z-.85*sin(a),.28,.072,.31,_steel,0,a)
    for tag,p in g.obstacles.items():
        if tag in g.gone or abs(X-p.x)+abs(Z-p.z)>54:continue
        if p.material=='furniture':
            box(p.x,(p.lo+p.hi)*.5,p.z,p.w*2,p.hi-p.lo,p.d*2,_pine,5)
            box(p.x,p.hi,p.z,p.w*2+.1,.1,p.d*2+.1,_iron)
        else:
            electric=p.material=='fence'
            for a in (-1,0,1):box(p.x+p.w*a,p.lo+.8,p.z,.12,1.7,.18,_iron)
            for a in range(5):box(p.x,p.lo+.23+a*.317,p.z,p.w*2,.039 if electric else .262,.12,_sea if electric else _pine,7 if electric and p.building not in g.dark else 5)
    for i,kit in g.builds.items():
        b=districts2.BUILDINGS[i]
        if abs(X-b.x)+abs(Z-b.z)>68:continue
        x,y,z=b.x,b.y,b.z+b.d
        on=7 if i not in g.dark else 0
        if 'Generator' in kit:
            box(x+2.18,y+.5,z-1,1.21,.94,.88,_iron,6)
            box(x+2.18,y+.99,z-1,1.22,.09,.9,_amber,2)
            for a in (-.49,.49):box(x+2.18+a,y+.51,z-1,.074,1.03,.94,_amber)
            box(x+2.18,y+.74,z-1.45,.27,.092,.04,_sea,on)
        if 'Gun locker' in kit:
            box(x,y+1.11,b.z-b.d+.62,1.95,2.22,.85,_iron,6)
            box(x,y+1.4,b.z-b.d+1.07,.28,.12,.07,_amber)
        if 'Camera' in kit:
            box(x,y+2.91,z+.35,.35,.25,.45,_steel)
            box(x,y+2.87,z+.6,.14,.124,.14,_iron)
        if 'Detector' in kit:box(x+1.44,y+1.87,z+.2,.14,.36,.12,(.95,.09,.02),8 if on else 0)
        if 'Floodlights' in kit:
            for a in (-4,4):
                box(x+a,y+3.22,z+.28,1.23,.46,.39,_iron)
                box(x+a,y+3.22,z+.48,1.08,.36,.045,(.91,.83,.6),on)
        if 'Brace door' in kit and b.door not in g.gone:
            for a in (-.68,.68):box(x,y+1.23,z+.155,2.78,.16,.13,_pine,5,roll=a)
        if 'Trap' in kit:
            for a in range(7):box(x-1+a*.32,y+.124,z+1.87,.078,.26,.94,_steel,roll=.45)
    for x,y,z in g.camps:
        if abs(X-x)+abs(Z-z)>50:continue
        box(x,y+.06,z,2.77,.12,2.51,_iron)
        for a in (-1,1):
            box(x+a*.7,y+.86,z,2.26,.1,2.68,(.36,.45,.26),roll=-a*.87)
            box(x,y+.86,z+1.2*a,.074,1.77,.074,_pine)
    for start,x,y,z,a,b,c,name in g.noise_lures:
        s=min(1,max(0,(t-start-.4)/.73))
        x+=(a-x)*s;y+=(b-y)*s+9*s*(1-s);z+=(c-z)*s
        box(x,y,z,.14,.24,.14,_iron,roll=6*s)
        box(x,y+.063,z,.16,.08,.16,_amber if name=='Flashbang' else _sea,8)
    for k in g.scars:
        p=g.obstacles.get(k) or districts2.TAGS[k]
        if k in g.gone or abs(X-p.x)+abs(Z-p.z)>32:continue
        # Keep damage marks on the surface. The road mesh sits just below deck height.
        wide=p.w>p.d
        if p.material in ("bridge","roof") or p.hi-p.lo < .55:
            length=min(.28,max(p.w,p.d)*.36)
            width=min(.10,min(p.w,p.d)*.5)
            y=p.hi+(-.012 if 24000<=k<=24002 else .003)
            for j in range(5):
                u,v=(j-2)*length*.78,width*.43*sin(3.8*j)
                dx,dz=(u,v) if wide else (v,u)
                box(p.x+dx,y,p.z+dz,length,.008,.025,(.095,.069,.045),
                    yaw=(0 if wide else pi/2)+.32*(-1)**j)
            continue
        yaw=0 if wide else pi/2
        size=min(.32,(p.hi-p.lo)/6,max(p.w,p.d)*.95)
        for j in range(5):
            off=.27*size*sin(4*j)
            box(p.x+off*cos(yaw),p.lo+(j+1)*size,p.z+off*sin(yaw),
                .03,size*1.32,2*min(p.w,p.d)+.018,(.084,.074,.061),yaw=yaw,roll=.63*(-1)**j)
    for start,k,p,vx,vz in g.rubble:
        if abs(X-p.x)+abs(Z-p.z)>45:continue
        age=t-start
        col=_rubblePaint.get(p.material,(.43,.4,.35))
        if p.material in ('pole','tree'):
            l=min(12,p.hi-p.lo)
            a=1.51*ease(age,0.,1.06)
            yaw=math.atan2(vx,vz)
            x,z=p.x+.5*l*sin(yaw)*sin(a),p.z+.5*l*cos(yaw)*sin(a)
            box(x,p.lo+.11+.5*l*cos(a),z,1.55*p.w,l,1.55*p.w,col,5,yaw,a)
        n=16 if age<1.5 else 7
        floor=p.lo if p.material not in ('roof','bridge') else nav.surface(p.x,p.z)
        unit=.052 if p.material=='glass' else .15 if p.material in ('tree','furniture','fence') else .34
        for j in range(n):
            phi=j*2.4+.11*k
            u=min(age,.61+j*.041)
            d=unit*(.81+.48*sin(j*4.17))
            x=p.x+sin(phi)*(p.w+u*2.54)+vx*u
            z=p.z+cos(phi)*(p.d+u*1.59)+vz*u
            y=max(floor+d*.27,p.lo+.58*(p.hi-p.lo)+age*(1+j*.24-6*age))
            box(x,y,z,d*(1.4+.12*j),d*.47,d,col,3 if p.material=='glass' else 0,phi+u*3.1,u*3.5 if y>floor+d else sin(phi)*.17)
    if rows:
        count=min(len(rows),8192)
        _salBuf.write(np.array(rows[:count],dtype='f4').tobytes())
        noise.use(2)
        assign(_salProg,tm=t,vp=vp.T,cam=cam,flare=fl,noiseTex=2,stencil=2,contact=2,base=(0.,0.,0.),dims=(1.,1.,1.),lamps=(0.,0.,0.),focusCam=cam,focusHero=(0.,-1.,0.))
        _salGeo.render(instances=count)

def salvageDust(g,VP,C,f):
    rows=[]
    for start,k,p,vx,vz in reversed(g.rubble):
        age=g.t-start
        if age>2.:break
        if abs(C[0]-p.x)+abs(C[2]-p.z)>58:continue
        q=_fxSeeds[k%len(_fxSeeds),:62]
        a=np.zeros((len(q),12),'f4')
        a[:,0]=p.x+(q[:,0]-.5)*(p.w*2+3*age)+vx*age
        a[:,1]=p.lo+q[:,1]*(1.28+age*1.7)
        a[:,2]=p.z+(q[:,2]-.5)*(p.d*2+3*age)+vz*age
        a[:,6]=.09+.26*q[:,4]+age*.22
        a[:,7]=a[:,6]
        a[:,8:11]=(.67,.68,.64) if p.material in ('concrete','glass','metal') else (.64,.53,.38)
        a[:,11]=.21*(1.-age*.5)**2
        rows.append(a)
    if rows:cloud(rows,VP,f)

def fieldLight(g,C):
    car=g.ride
    r=0.
    if car:
        a=car.yaw; d=(sin(a),-.08,-cos(a))
        pt=(car.x+1.52*d[0],car.y+1.,car.z+1.52*d[2])
        if car.lights and car.health>=41:r=36.
    else:
        pt=(g.x,g.floor+1.45,g.z)
        d=(sin(g.pan)*cos(g.elev),sin(g.elev),-cos(g.pan)*cos(g.elev))
        if g.lamp:r=21.
    light=(0.,0.,0.,0.)
    for i,kit in g.builds.items():
        if i in g.dark:continue
        b=districts2.BUILDINGS[i]
        if abs(b.x-C[0])+abs(b.z-C[2])<40:
            light=(b.x,b.y+2.95,b.z+(b.d if 'Floodlights' in kit else 0.),20. if 'Floodlights' in kit else 9.)
            break
    return dict(clockFX=(g.night,g.sunset,g.mud,max(0.,1.-(g.t-g.flash_white)*1.58)),beam=(float(pt[0]),float(pt[1]),float(pt[2]),r),beamaim=d,houseLight=light)
