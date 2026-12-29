#version 330
uniform sampler2D refl,noiseTex,soil,bathymetry;
uniform vec2 depthGrid;
uniform mat4 iv,vp;
uniform float t,f,shower;
uniform vec3 cam,feet1,feet2,pelvis,flare,hero;
uniform vec4 hit[10];
in vec2 tc;
out vec4 o;
float noise(vec2 p){return textureLod(noiseTex,p/512.,0.).x-.5;}
float sq(vec2 v){return dot(v,v);}
void main(){
    vec3 ray=(iv*vec4((tc-.5)*vec2(1.,.5625)/f,-1,0)).xyz;
    if(ray.y>=-.00001)discard;
    vec3 p=cam-ray*cam.y/ray.y;
    vec2 q=p.xz;
    bool ocean=length(q)>140.;
    vec4 clip=vp*vec4(p,1.);
    gl_FragDepth=clip.z/clip.w*.5+.5;
    vec3 dir=normalize(ray);
    float dst=length(p-cam);
    vec2 dv=dir.xz/max(.00001,length(dir.xz));
    vec2 warp=vec2(noise(q*vec2(7,14)+t*1.42),noise(q*vec2(5.,10.)-t*1.53))+
              .48*vec2(noise(q*39.+t*4.),noise(q*29.-t*4.6));
    float w=0.,foam=0.;
    for(int i=0;i<10;i++){
        float dt=t-hit[i].x;
        if(dt<=0.||dt>3.6)continue;
        float r=length(q-hit[i].yz);float b=r-.34-1.75*dt;
        float e=exp(-dt*.89-abs(b)*3.8)*hit[i].w;
        w+=cos(b*21.)*e;
        foam+=e*max(0.,sin(b*23.));
    }
    float gust=noise(q*vec2(1.81,5.43)+vec2(.86*t,-t))*.73+warp.y*.38;
    float gx=dv.x-.374+.049*warp.x+.024*warp.y;
    float sunGlint=(.49*exp(-7.9*abs(gx))+.70*exp(-29.*abs(gx)))*smoothstep(.44,.89,-dv.y);
    float sh=.41*exp(-.12*sq(q-pelvis.xz))+.5*exp(-2.*length(q-feet1.xz))+.5*exp(-2.*length(q-feet2.xz));
    vec2 postD=vec2(abs(q.x)-8.4,q.y+5.8);
    vec2 dockD=q-vec2(-11.38,-15.20);
    vec2 human=q-hero.xz;
    vec2 cape=human+vec2(.24,-.421);
    float reach=dot(cape,vec2(.5,-.866));
    float side=dot(cape,vec2(.866,.5));
    sh+=(.12*exp(-1.81*reach*reach-6.5*side*side)+.29*exp(-3.4*sq(human))+.24*exp(-17.*sq(human)))*exp(-hero.y);
    sh+=.43*exp(-1.42*sq(postD))+.48*exp(-.24*sq(dockD));
    float impactRain=0.;
    if(shower>.04 && dst<35.){
        vec2 cell=q*2.8;
        float life=fract(t*1.85+noise(floor(cell)*11.3)*44.);
        vec2 rc=fract(cell)-.5;
        float phase=length(rc)-.47*life;
        impactRain=shower*(1.-life)*exp(-840.*phase*phase);
        warp+=impactRain*rc*2.6;
    }
    vec2 z=tc+(.48+smoothstep(2.,10.,dst)*.49)*(warp*vec2(.019,.038)+vec2(0.,.043*w));
    vec3 ref=texture(refl,z).rgb;
    vec2 bed=q+warp*.045+dv*.14;
    vec4 b=texture(soil,bed*.175);
    float shade=texture(soil,bed.yx*.083).r;
    vec3 gravel=mix(vec3(.287,.231,.181),vec3(.203,.239,.244),smoothstep(-.37,.38,noise(bed*2.)))*(.31+b.r*.79+.70*shade);
    vec3 water=mix(gravel,vec3(.107,.148,.149),.16+.26*noise(bed*.4));
    vec3 facet=normalize(vec3(.115*warp.x,1.,.124*warp.y+.061*w));
    float grazing=1.-clamp(dot(-dir,facet),0.,1.);
    float fres=.19+.72*pow(grazing,3.);
    water=mix(water,ref*vec3(.89,.932,.95),fres);
    water+=vec3(.592,.668,.734)*smoothstep(.222,.593,gust)*(.26+.24*warp.x)*smoothstep(.06,.47,-dir.y);
    water+=vec3(1.,.74,.429)*sunGlint*(.33+.88*smoothstep(.079,.498,gust))*(1.-smoothstep(.121,.75,-dir.y));
    water*=1.-min(.83,sh);
    water+=impactRain*vec3(.22,.26,.29);
    water+=vec3(.17,.2,.2)*(foam*2.+w*.32)+.18*smoothstep(.44,.76,warp.y);
    vec3 mirrorFl=flare*vec3(1,-1,1);
    water+=vec3(1,.19,.04)*.5*exp(-length(normalize(mirrorFl-cam)-dir)*8.)*(1.+warp.y);
    if(ocean){
        float ripple=sin(q.x*.83+q.y*1.2+t*2.14+warp.x*1.3);
        vec2 lookup = (q-vec2(0.,depthGrid.x))*depthGrid.y;
        float depth=4.;
        if(max(abs(lookup.x),abs(lookup.y))<.498)
            depth=textureLod(bathymetry,.5+lookup,0.).r*6.-2.;
        float pool=smoothstep(.22,3.46,depth);
        vec3 tint=mix(vec3(.115,.314,.279),vec3(.024,.154,.184),pool);
        // Depth absorbs the warm bed colour. Preserve reflected sky and
        // silhouettes at grazing angles, even above the deepest channels.
        float scatter=(.52+.17*pool-.18*gust-.069*ripple)*(1.-.43*fres);
        water=mix(water,tint,clamp(scatter,.16,.85));
        float glitter=clamp(dot(reflect(dir,facet),normalize(vec3(.49,.56,-.86))),0.,1.);
        water+=vec3(.76,.594,.374)*pow(glitter,155.)*(.52+.28*gust);
        // Surface streaks drift downstream through the deeper channels.
        vec2 current=abs(q.x)<125. && q.y<230. ? q.yx : q;
        float shear=noise(current*vec2(2.7,.37)-vec2(.18,t*.64)+warp*.19);
        float shoal=(1.-smoothstep(.03,.72,depth+.21*warp.x));
        float lace=smoothstep(.18,.62,warp.y+.34*ripple+.65*shear);
        water+=vec3(.55,.69,.611)*lace*(.45*shoal+.073*pool);
        water+=vec3(.42,.52,.49)*smoothstep(.69,1.42,warp.x*.4+gust*.71+.56*ripple);
    }
    if(abs(q.x)<20. && q.y> -44.)water+=.35*vec3(.83,.92,.94)*smoothstep(31.,36.,-q.y)*(.63+gust*.43);
    water=mix(water,vec3(.49,.57,.61),smoothstep(51.,218.,dst));
    o=vec4(water,1.);
}
