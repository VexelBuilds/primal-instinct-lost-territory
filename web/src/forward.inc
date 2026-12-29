"""Additional world passes use the existing HDR targets, lens, rain and post effects."""
import arch
front_fs="""#version 330
in vec3 fp,fn;
flat in int tag;
uniform vec3 eye,lightAt;
uniform float wet,clock;
uniform sampler2D grain;
out vec4 o;
void main(){
 vec3 n=normalize(fn),v=normalize(eye-fp);
 vec2 p=abs(n.y)>.75?fp.xz:(abs(n.x)>.78?fp.zy:fp.xy);
 float q=texture(grain,p*.074).r-.5;
 float stain=texture(grain,p*.003).y-.5;
 vec3 c=vec3(.39,.39,.34);
 if(tag==1)c=vec3(.149,.185,.178);
 if(tag==2)c=vec3(.332,.253,.151);
 if(tag==3)c=vec3(.89,.346,.046);
 if(tag==4)c=vec3(.85,.84,.72);
 if(tag==5)c=vec3(2.3,1.3,.41);
 if(tag==6)c=vec3(.054,.117,.156)+pow(1.-abs(dot(v,n)),3.)*vec3(.4,.55,.62);
 if(tag==7)c=vec3(.74,.071,.019);
 if(tag==8)c=vec3(.035,.042,.045);
 if(tag==9)c=vec3(.19,.23,.096);
 if(tag==10)c=vec3(.14,1.3,1.21);
 if(tag==12)c=vec3(.294,.48,.52)+.09*q;
 if(tag==13) {
   float lines=step(.37,fract(p.y*39.))*(.5+.47*sin(4.*p.x+clock));
   c=vec3(.04,.18,.21)+vec3(.09,.72,.75)*lines;
 }
 if(tag==14)c=mix(vec3(.072,.071,.067),vec3(.917,.571,.08),step(.5,fract((p.x+p.y)*1.68)));
 if(tag==15) {
   // Recessed glazing, different panels lit in occupied buildings, fluted mullions.
   vec2 uv=p*vec2(.463,.298);
   vec2 edge=abs(fract(uv)-.5);
   float lamp=step(.845,fract(sin(dot(floor(uv),vec2(8.57,39.4)))*2749.647));
   float sky=smoothstep(-.64,.18,reflect(-v,n).y+.1*stain+.065*q);
   c=mix(vec3(.042,.089,.13),vec3(.35,.465,.52),sky)+.013*sin(uv.y*47.);
   c=mix(c,vec3(1.1,.81,.41)*(.67+edge.y*.62),lamp);
   c=mix(c,vec3(.05,.079,.089),smoothstep(.411,.43,edge.x));
   c=mix(c,vec3(.149,.184,.181),smoothstep(.369,.402,edge.y));
   c+=vec3(.083,.109,.122)*pow(max(0.,1.-abs(dot(v,n))),4.);
 }
 if(tag==16)c=vec3(.867,.922,.953);
 if(tag==18){
   vec2 seam=abs(fract(p*.84)-.5);
   c=mix(vec3(.35,.38,.36),vec3(.13,.14,.129),smoothstep(.465,.5,max(seam.x,seam.y)));
   c*=.68+q*.19+.17*stain+.2*exp(-.61*length(p-floor(p)-.5));
 }
 if(tag==19)c=vec3(.179,.193,.137)*(.82+q+stain);
 if(tag==24){
   if(fract(sin(dot(gl_FragCoord.xy,vec2(.42,.93)))*2365.81)>.34)discard;
   c=vec3(.18,.185,.172);
 }
 if(tag==20){
   vec3 k=texture(grain,(p+q*.14)*.036).rgb;
   float layers=sin(5.3*fp.y+11.*k.b+stain*17.);
   c=mix(vec3(.068,.075,.11),vec3(.23,.251,.215),.38+.58*k.r+.087*layers);
   c*=.72+.37*k.b+.13*layers+.36*stain;
   n=normalize(n+.46*(k-.5));
 }
 if(tag==21 || tag==22){
   vec2 flow=p*vec2(.53,1.2)+vec2(.22,-1.1)*clock;
   vec3 bubbles=texture(grain,flow*.154+q*.03).rgb;
   float froth=smoothstep(.37,.81,bubbles.r+.31*q+stain);
   n=normalize(n+(bubbles-.5)*1.7);
   c=mix(vec3(.031,.178,.218),vec3(.42,.615,.577),.64*bubbles.g+.3*q);
   c=mix(c,vec3(.83,.96,.93),tag==22?.81+.19*froth:.64*froth);
 }
 if(tag==23)c=vec3(.05,3.1,2.42)*(.72+.32*sin(2.2*clock+fp.z+fp.x*3.4));
 if(tag==17)c=vec3(.061,.31,.38)+vec3(.54,.92,1.)*max(0.,.71+.61*sin(clock+p.x*1.59+p.y*2.));
 if(tag==11)c=vec3(3.6,.33,.036)*(.82+.19*sin(clock*17.+fp.y));
 float dl=max(0.,dot(n,normalize(vec3(.5,.63,-.86))));
 float ribs=tag==1?.08*sin(p.x*38.):0.;
 float spec=pow(max(0.,dot(normalize(v+normalize(vec3(.5,.63,-.86))),n)),29.);
 c=(c*(.49+.53*dl+stain*.26+q*.13+ribs)+spec*(.09+.22*wet))*(.94-.12*wet);
 c+=vec3(1.,.196,.039)*1.65/(1.+.29*dot(fp-lightAt,fp-lightAt));
 c=mix(c,vec3(.49,.57,.61),1.-exp(-.0057*length(fp-eye)-.000034*dot(fp-eye,fp-eye)));
 o=vec4(c,1.);
}"""
front_p=ctx.program(vertex_shader="""#version 330
in vec3 point0,normal0,anchor,ext;
in float color;
uniform mat4 vp,body;
uniform float clock;
out vec3 fp,fn;
flat out int tag;
void main(){
 fp=(body*vec4(anchor+point0*ext,1.)).xyz;
 fn=mat3(body)*normal0;tag=int(color+.5);
 if(tag==20){
   float frac=dot(anchor,vec3(.263,.418,.774));
   fp.xz+=point0.xz*(.21*sin(frac+point0.y*1.58));
   fp.y+=.25*sin(dot(fp.xz,vec2(1.32,.77)));
 }
 if(tag==21||tag==22){
   fp.x+=.158*sin(2.*clock+.61*fp.z);
   fp.z+=.31*sin(3.5*clock+.36*fp.x);
   fp.y+=.14*sin(clock*3.+fp.x*1.93+fp.z);
 }
 if(tag==23)fp.x+=.13*sin(clock*1.5+fp.y+fp.z);
 gl_Position=vp*vec4(fp,1.);
}""",fragment_shader=front_fs)
wing_p=ctx.program(vertex_shader="""#version 330
in vec3 point0,normal0;
in vec2 flags;
uniform mat4 vp,bodies[5];
out vec3 fp,fn;
flat out int tag;
void main(){
 mat4 m=bodies[int(flags.y+.5)];
 fp=(m*vec4(point0,1.)).xyz;
 fn=mat3(m)*normal0;tag=int(flags.x+.5);
 gl_Position=vp*vec4(fp,1.);
}""",fragment_shader=front_fs)
airframes=[]
with np.load(ROOT/'flight.npz') as parts:
    for j in range(3):
        airframes.append(ctx.vertex_array(wing_p,[(ctx.buffer(parts['v'+str(j)]),'3f 3f 2f','point0','normal0','flags')],ctx.buffer(parts['i'+str(j)])))
def frontierVAO():
    points=[]
    for i in range(3):
        for s in (-1,1):
            for a,b in ((-1,-1),(1,-1),(1,1),(-1,-1),(1,1),(-1,1)):
                points.append([*np.roll([s,a,b],i),*np.roll([s,0,0],i)])
    buf=ctx.buffer(reserve=8192*7*4,dynamic=True)
    vao=ctx.vertex_array(front_p,[(ctx.buffer(np.array(points,'f4')),'3f 3f','point0','normal0'),(buf,'3f 3f 1f/i','anchor','ext','color')])
    def draw(rows,body=None):
        if not len(rows):return
        buf.write(np.ascontiguousarray(rows[:8192],dtype='f4'))
        assign(front_p,body=(eye() if body is None else body).T)
        vao.render(vertices=36,instances=min(len(rows),8192))
    return draw
front_batch=frontierVAO()

# The harness moves with the animated player, not the camp update timer.
def canopy_panels():
    # Tilt the nine existing cells along their arc. Their adjoining edges
    # then share a height instead of leaving air gaps at the wingtips.
    for j in range(-4, 5):
        slope = -0.124 * j / 0.54
        half = 0.27 * sqrt(1.0 + slope * slope)
        cell = T(j * 0.54, 4.89 - j*j*0.062, 0) @ Z(math.atan(slope))
        yield cell, [(0, 0, 0, half + 0.008, 0.075, 1.5, 3 if j % 2 else 4)]


canopy = tuple(canopy_panels())


def draw_chute(g):
    body = T(g.x, g.floor, g.z) @ Y(-g.facing)
    for cell, box in canopy:
        front_batch(box, body @ cell)
    chest = g.pose[ranger.names.index("chest")]
    for side in (-1, 1):
        shoulder = ranger.point(chest, np.array([side * 0.183, 1.395, 0.0]))
        tip = ranger.point(body, np.array([side * 1.62, 4.332, 0.0]))
        axis = tip - shoulder
        mid = (tip + shoulder) * 0.5
        length = float(np.linalg.norm(axis))
        front_batch([(0, 0, 0, 0.016, length * 0.5, 0.016, 1)],
                    T(*mid) @ turn([0, 1, 0], axis))


include("shipyard")
include("railpass")

def drawForward(g,vp,cam,fl,mirror):
    e=g.exp
    if not e.live and not e.parts:return
    ctx.enable_only(gl.DEPTH_TEST)
    noise.use(6)
    params=dict(vp=vp.T,eye=cam,wet=g.storm,lightAt=fl,clock=g.t,grain=6)
    assign(front_p,**params)
    if e.live:
        for i,(x,z,_) in enumerate(arch.SITES):
            if abs(x-cam[0])<235 and abs(z-cam[2])<235:
                front_batch(e.facades.get(i,arch.towns[i]))
        for i,(x,z,_) in enumerate(arch.EXT_SITES):
            if abs(x-cam[0])<340 and abs(z-cam[2])<340:
                front_batch(e.facades.get(i+12,arch.towns[i+12]))
        if getattr(g,"elevator",None):
            x,y,z=g.x,g.floor,g.z
            front_batch([(x,y-.06,z,1.38,.06,1.38,14),
                        (x,y+1.55,z-1.39,1.38,1.55,.043,1),
                        (x,y+1.28,z-1.33,.28,.11,.01,10)])
    front_batch(e.parts)
    if e.live and abs(cam[0]-1078)<306 and abs(cam[2])<500:drawRails(g,params)
    if g.tow_line:
        truck, wreck = g.tow_line
        start = ranger.point(species.chassis(truck,g.t), np.array([0.,1.84 if truck.winch_truck else .61,truck.length-.1]))
        end = np.array([wreck.x,wreck.y+.77,wreck.z])
        cable=end-start
        length=float(np.linalg.norm(cable))
        if length>.25:
            front_batch([(0,0,0,.027,length*.5,.027,4)],
                        T(*((start+end)*.5)) @ turn([0,1,0],cable))
    if e.chute:
        draw_chute(g)
    for car in g.vehicles:
        if getattr(car,"edition",-1)==12:continue
        if abs(car.x-cam[0])+abs(car.z-cam[2])>165:continue
        if car is g.ride and getattr(car,"cab_view",False) and not mirror:continue
        if getattr(car,"edition",-1) in (1,3,6,13,14,15,16,17):
            naval_rig(car.edition,species.chassis(car,g.t),params,car)
        if hasattr(car,'wing'):
            m=species.chassis(car,g.t)
            spin=Z(car.rotor_angle)
            bones=[m,m@T(0,0 if car.gear else .88,0)]
            for pt in ((0,1.47,-3.43),(-2.61,2.48,-2.69),(2.61,2.48,-2.69)):
                bones.append(m@at(spin,np.array(pt)))
            assign(wing_p,**params,bodies=np.stack(bones).transpose(0,2,1))
            airframes[car.wing].render()
        if car.snorkel or car.winch:
            fittings=[]
            if car.snorkel:
                fittings.extend([(-car.width,.98,-.69,.071,.91,.075,8),
                    (-car.width,1.95,-.77,.114,.098,.17,1),
                    (-car.width,1.95,-.948,.079,.067,.014,8)])
            if car.winch:
                fittings.extend([(0,.63,car.length,.41,.17,.12,1),
                    (0,.62,car.length+.12,.3,.1,.094,4),
                    (0,.56,car.length+.26,.07,.094,.047,3)])
            if car.winch_truck:
                fittings.extend([(0,1.22,2.77,1.15,.21,.19,14),
                    (0,1.93,car.length-.24,.45,.185,.16,1)])
                for side in (-1,1):
                    fittings.extend([(side*.83,1.84,2.62,.11,.56,.13,3),
                        (side*.83,2.48,2.62,.121,.09,.133,5 if int(g.t*3)%2 else 3)])
            front_batch(fittings,species.chassis(car,g.t))
        if getattr(car,"door_lost",False):
            front_batch([(-car.width,.81,.54,.036,.18,.044,3)],species.chassis(car,g.t))
        if getattr(car,'kitparts',None):
            front_batch(car.kitparts,species.chassis(car,g.t))
    excursion(g,params)
    if getattr(g.ride,"edition",-1)==12 and g.show_driver_weapon and not mirror:
        drawGun(g,vp,cam,g.t,fl,mirror)
    if mirror or not e.actors:return
    ssmap.use(9)
    assign(human,vp=vp.T,eyePt=cam)
    for x,y,z,yaw,*group in e.actors:
        if abs(x-cam[0])+abs(z-cam[2])>75:continue
        pose=e.stand if group or g.ride or g.captured or g.recovery or g.pinned else T(-g.x,-g.floor,-g.z)@g.pose
        body=T(x,y,z)@Y(yaw)
        assign(human,faction=float(group[0]) if group else 0.,bones=(body@pose).transpose(0,2,1))
        humanVAO.render()
    assign(human,faction=0.,bones=g.pose.transpose(0,2,1))
