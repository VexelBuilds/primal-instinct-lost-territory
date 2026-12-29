"""Single-pass, skinned hard-surface overlays. The models share one shader,
and remain unloaded until the first matching deployment."""
ship_program = None
ship_models = {}
def ship_model(n):
    global ship_program
    if ship_program is None:
        ship_program = ctx.program(vertex_shader="""#version 330
in vec3 point0,normal0;
in vec2 flags;
uniform mat4 vp,rigid[3];
out vec3 world,slope,localPoint;
flat out int tag;
void main(){
 mat4 m=rigid[int(flags.y+.5)];
 world=(m*vec4(point0,1.)).xyz;
 slope=mat3(m)*normal0;
 localPoint=point0;
 tag=int(flags.x+.5);
 gl_Position=vp*vec4(world,1.);
}""",fragment_shader="""#version 330
in vec3 world,slope,localPoint;
flat in int tag;
uniform sampler2D grain;
uniform vec3 eye,lightAt;
uniform float wet,clock,wear,lit;
out vec4 o;
void main(){
 vec3 n=normalize(slope),v=normalize(eye-world);
 vec3 l=normalize(vec3(.46,.68,-.82));
 vec2 uv=localPoint.xz+vec2(.34,.74)*localPoint.y;
 vec3 grit=texture(grain,uv*.099).rgb;
 float dirt=texture(grain,uv*.011).g;
 float chips=smoothstep(.51,.63,grit.b*.43+dirt*.54+.13*wear);
 vec3 c=vec3(.235,.274,.272);
 if(tag==1)c=vec3(.044,.054,.057);
 if(tag==2)c=vec3(.837,.81,.67);
 if(tag==3)c=vec3(.932,.344,.04);
 if(tag==4)c=vec3(1.,.82,.51)*(.23+2.4*lit);
 if(tag==5)c=vec3(.028,.105,.136);
 if(tag==6)c=vec3(1.2,.06,.029);
 if(tag==7)c=mix(vec3(.17,.19,.085),vec3(.32,.298,.181),smoothstep(.41,.51,dirt));
 if(tag==8)c=vec3(.873,.61,.145);
 if(tag==9)c=vec3(.073,.329,.365);
 if(tag!=5 && tag!=4){
    c=mix(c,vec3(.113,.082,.054),.48*chips);
    c*=.81+.22*grit.r+.14*dirt;
    n=normalize(n+(grit-.5)*.058);
 }
 float glossy=smoothstep(.04,.85,dot(n,l));
 float gloss=pow(max(dot(normalize(v+l),n),0.),tag==5?96.:36.);
 float fresnel=pow(1.-max(.0,dot(v,n)),3.);
 float strength=tag==5?.74:tag==1?.014:.14+.18*wet;
 vec3 sky=mix(vec3(.057,.082,.074),vec3(.47,.59,.66),smoothstep(-.08,.15,reflect(-v,n).y));
 c=c*(.46+.60*glossy)+strength*(gloss*.91+sky*(.17+.83*fresnel));
 c+=vec3(.94,.41,.16)*1.31/(1.+.34*dot(world-lightAt,world-lightAt));
 float d=distance(world,eye);
 c=mix(c,vec3(.49,.57,.61),1.-exp(-.0057*d-.000034*d*d));
 o=vec4(c,1.);
}""")
    if n not in ship_models:
        with np.load(ROOT/'vessels.npz') as data:
            ship_models[n]=ctx.vertex_array(ship_program,[(ctx.buffer(data['v'+str(n)]),'3f 3f 2f','point0','normal0','flags')],ctx.buffer(data['i'+str(n)]))
    return ship_models[n]


def naval_rig(n,m,params,c=None):
    vao=ship_model(n)
    joints=[m,m,m]
    if n in (6,13):
        a=m@Y(-getattr(c,'turret',0.))
        b=a@at(X(getattr(c,'gun_pitch',0.)),np.array([0.,1.86,-1.]))
        joints=[m,a,b@T(0,0,getattr(c,'kickback',0.))]
    if n==15:
        for j,s in enumerate((-1,1)):
            joints[j+1]=m@at(Z(s*c.rotor_angle),np.array([s*.83,-.35,2.33]))
    if n==16:
        joints[1]=m@Y(params['clock']*1.97)
    assign(ship_program,**params,rigid=np.stack(joints).transpose(0,2,1),
           wear=1.-getattr(c,'health',100.)*.01, lit=float(getattr(c,'lights',True)))
    vao.render()


def excursion(g,params):
    lost=getattr(g.exp,"lost_door",None)
    if lost and 0<=g.t-lost[0]<18.:
        when,x,y,z,a,speed,width=lost
        t=min(1.18,g.t-when)
        x+=sin(a)*t*speed*.56-cos(a)*(width+t*2.14)
        z-=cos(a)*t*speed*.56+sin(a)*(width+t*2.14)
        y=max(nav.surface(x,z)+.08, y+2.12*t-4.93*t*t)
        m=T(x,y,z)@Y(-a+t*.96)@Z(min(1.571,t*2.46))
        front_batch([(0,0,0,.055,.365,.549,1),(0,.54,0,.035,.191,.461,6),
                     (0,.746,0,.052,.027,.552,1),(0,.55,.512,.048,.224,.038,1),
                     (0,.55,-.512,.048,.224,.038,1)],m)
    if g.swimming and getattr(g.exp,"dive_kit",False):
        naval_rig(18,g.pose[ranger.names.index("chest")],params)
        if getattr(g.exp,"scooter",False):
            naval_rig(19,g.pose[ranger.names.index("hip")],params)
    for shot in getattr(g.exp,'shells',()):
        dx,dy,dz=shot[3:6]
        pos=T(*shot[:3])@turn([0.,0.,1.],[dx,dy,dz])
        front_batch([(0,0,0,.081,.081,.34,5),(0,0,-.56,.036,.036,.77,3)],pos)
