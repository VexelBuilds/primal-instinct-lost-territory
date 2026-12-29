"""A lazy instanced railway, articulated rolling stock and local cab controls."""
import railway
railpass=None

def prepare_rail():
    # The main and branch lines share the terrain's analytical centreline.
    frames=[]
    for route, start,count in [(False,0,math.ceil(railway.LAP)),(True,railway.HALF+65,340)]:
        for i in range(count):
            x,z,a=railway.route(i+start,route)
            frames.append((x,4.,z,math.cos(a),math.sin(a),1/math.cos(a) if route and math.cos(a)>0 else -1/math.cos(a) if route else 1.))
    pts=[]
    for u,v,w,a,b,c,k in [(0,.044,0,1.36,.059,.126,2),(-.82,.128,0,.066,.066,.515,1),(.82,.128,0,.066,.066,.515,1)]:
        for i in range(3):
            for s in (-1,1):
                for f,j in ((-1,-1),(1,-1),(1,1),(-1,-1),(1,1),(-1,1)):
                    pts.append([*(np.array((u,v,w))+np.roll([s,f,j],i)*np.array((a,b,c))),*np.roll([s,0,0],i),k])
    p=ctx.program(vertex_shader="""#version 330
in vec3 point0,normal0,location0,axes;
in float material;
uniform mat4 vp;
out vec3 fp,fn;
flat out int tag;
void main(){
 mat3 rot=mat3(axes.x,0.,axes.y,0.,1.,0.,-axes.y,0.,axes.x);
 fp=location0+rot*(point0*vec3(1.,1.,axes.z));
 fn=rot*normal0;tag=int(material+.5);
 gl_Position=vp*vec4(fp,1.);
}""",fragment_shader=front_fs)
    track=ctx.vertex_array(p,[(ctx.buffer(np.asarray(pts,'f4')),'3f 3f 1f','point0','normal0','material'),(ctx.buffer(np.asarray(frames,'f4')),'3f 3f/i','location0','axes')])
    stock=ctx.program(vertex_shader="""#version 330
in vec3 point0,normal0;
in vec2 flags;
uniform mat4 vp,body;
uniform float spin,clock,wet,speed;
out vec3 pos,norm,uv;
flat out int tag;
mat2 rot(float a){return mat2(cos(a),sin(a),-sin(a),cos(a));}
void main(){
 vec3 p=point0,n=normal0;
 int bone=int(flags.y+.5);
 if(bone>0 && bone<5){
    vec2 centre=vec2(.42,bone==1?-3.43:bone==2?-1.87:bone==3?1.87:3.43);
    p.yz=centre+rot(spin)*(p.yz-centre);
    n.yz=rot(spin)*n.yz;
 }
 if(bone==5 || bone==6){
    vec2 centre=vec2(bone==5?-.69:.69,2.69);
    mat2 m=rot((.74*sin(clock*4.21)+.63)*smoothstep(.04,.48,wet)-.23);
    p.xy=centre+m*(p.xy-centre);
    n.xy=m*n.xy;
 }
 if(bone==7){
    vec2 centre=vec2(2.403,-2.91);
    p.yz=centre+rot(-speed*.59)*(p.yz-centre);
 }
 if(bone==8){
    vec2 centre=vec2(-.61,2.541);
    p.xy=centre+rot(1.2-speed*2.4)*(p.xy-centre);
 }
 pos=(body*vec4(p,1.)).xyz;norm=mat3(body)*n;uv=point0;
 tag=int(flags.x+.5);
 gl_Position=vp*vec4(pos,1.);
}""",fragment_shader="""#version 330
in vec3 pos,norm,uv;
flat in int tag;
uniform sampler2D grain;
uniform vec3 eye,lightAt;
uniform float wet,wear,inside,lit,shade;
out vec4 o;
void main(){
 vec3 n=normalize(norm),v=normalize(eye-pos);
 if(tag==5 && (inside>.5 || wear>.25))discard;
 vec2 p=vec2(uv.z+.68*uv.x,uv.y+.21*uv.z);
 vec3 grit=texture(grain,p*.183).rgb;
 vec3 stain=texture(grain,p*vec2(.036,.007)).rgb;
 vec3 paint=vec3(.259,.29,.26);
 if(tag==1)paint=vec3(.053,.063,.068);
 if(tag==2)paint=vec3(.883,.81,.65);
 if(tag==3)paint=vec3(.657,.113,.035);
 if(tag==4)paint=vec3(.942,.52,.037);
 if(tag==5)paint=vec3(.019,.071,.087);
 if(tag==8)paint=vec3(.101,.124,.128)*(.32+1.12*smoothstep(.03,.43,fract((uv.y+uv.x*.1)*17.)));
 if(tag==9)paint=vec3(.164,.241,.209);
 if(tag==10)paint=vec3(.12,.229,.205);
 if(tag==12)paint=mix(vec3(.029),vec3(.976,.561,.048),step(.52,fract((abs(uv.x)+uv.y)*2.35)));
 float oxide=smoothstep(.596,.722,.39*grit.x+.41*stain.y+.2*stain.x+wear*.16);
 paint=mix(paint,vec3(.24,.086,.026),oxide*.83);
 paint*=.72+.36*grit.z+.18*stain.y;
 vec3 l=normalize(vec3(.51,.72,-.39));
 n=normalize(n+(grit-.5)*.073);
 float sky=smoothstep(-.27,.42,reflect(-v,n).y);
 float fres=pow(1.-max(.0,dot(n,v)),4.);
 float gloss=pow(max(.0,dot(n,normalize(l+v))),tag==5?76.:29.);
 vec3 tint=mix(vec3(.021,.053,.037),vec3(.477,.619,.709),sky);
 float sheen=tag==5?.76:(.099+wet*.145)*(1.-oxide);
 float ao=smoothstep(-.03,1.7,uv.y);
 vec3 c=paint*(.38+.71*max(.0,dot(n,l)))*(.45+.55*ao);
 c+=sheen*(gloss+tint*(.21+.79*fres));
 c*=shade;
 if(tag==6)c=vec3(1.,.793,.479)*(.16+lit*3.1);
 if(tag==7)c=vec3(1.65,.079,.013);
 if(tag==11)c=vec3(.73,1.37,.92);
 c+=vec3(.93,.36,.16)*1.21/(1.+.27*dot(pos-lightAt,pos-lightAt));
 float d=distance(eye,pos);
 c=mix(c,vec3(.476,.57,.61),1.-exp(-.005*d-.000035*d*d));
 o=vec4(c,1.);
}""")
    bodies={}
    with np.load(ROOT/"railstock.npz") as data:
        for name in data.files:
            pts=data[name]
            bodies[name]=(ctx.vertex_array(stock,[(ctx.buffer(pts),'3f 3f 2f','point0','normal0','flags')]),len(pts))
    return (p,track,len(frames),stock,bodies,railway.infrastructure())

def drawRails(g,params):
    global railpass
    if railpass is None:railpass=prepare_rail()
    p,track,count,stock,bodies,works=railpass
    assign(p,**params)
    track.render(vertices=108,instances=count)
    eye=params['eye']
    for x,z,rows in works:
        if abs(x-eye[0])+abs(z-eye[2])<215:front_batch(rows)
    for car in g.vehicles:
        if getattr(car,"edition",-1)!=12:continue
        if car.rail_breach and abs(eye[2]-70)<136:
            front_batch([(1106.,4.42,70.,1.4,.26,.16,14),(1106,4.95,70.,.08,.15,.08,11)])
        for i in range(8):
            x,z,a=railway.position(car,i)
            if abs(x-eye[0])+abs(z-eye[2])>168:continue
            moving=i<car.cars
            shake=.032*math.sin(car.rolling*1.24+i)*min(1.,abs(car.speed)*.09) if moving else 0.
            body=T(x,4.19+shake,z)@Y(-a)@Z(car.roll if i==0 else shake*.43)
            damage=car.damage_cells[i] if i else car.health
            if damage<=0:body=body@Z(.147)
            inside=g.ride is car and (car.cab_view or car.rail_walk or car.in_tunnel or g.show_driver_weapon)
            assign(stock,**params,body=body.T,wear=1.-damage*.01,lit=float(car.lights),
                   inside=float(inside),shade=.38 if x>1130 and abs(z)<48 else 1.,
                   spin=car.spin if moving else 0.,speed=float(car.speed/31.))
            for name in ('bed',str(i) if i else 'loco'):
                mesh,n=bodies[name]
                mesh.render(vertices=n)
            if not i and g.ride is car:
                spray=railway.exhaust(car,g.t)
                if spray:front_batch(spray,body)
