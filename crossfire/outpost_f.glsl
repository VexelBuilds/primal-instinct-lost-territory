#version 330
in vec3 P,N,q,u;
flat in vec3 dyes,mat,scale;
uniform sampler2D noiseTex,stencil;
uniform vec3 cam,flare;
uniform float tm,evac,power;
out vec4 o;
#include sight
void main(){
 if(P.y<-.035)discard;
 clearSight(P);
 int id=int(mat.x+.5);
 float len=length(P-cam);
 vec3 v=normalize(cam-P),n=normalize(N);
 if(dot(v,n)<0.)n=-n;
 vec3 r=q*scale,axis=abs(u),edge=(.5-abs(q))*scale;
 vec2 uv=axis.y>.68?r.xz:axis.z>.7?r.xy:r.zy;
 vec2 tex=uv+mat.y*39.;
 float seam=min(max(edge.x,edge.y),min(max(edge.z,edge.y),max(edge.z,edge.x)));
 float wear=1.-smoothstep(.0,.023,seam);
 vec3 cells=texture(noiseTex,tex*.098).rgb;
 float rust=texture(noiseTex,tex*.017).r*.64+.36*cells.r;
 float drip=texture(noiseTex,(tex*vec2(45.,2.3)+rust)/512.).g;
 vec3 col=dyes*mat.y;
 float spec=.17;
 float geo=0.;
 if(id==2) {
    float line=abs(fract((uv.x-uv.y)*1.9)-.5);
    col=mix(vec3(.08,.07,.07),col,smoothstep(.24,.26,line));
 }else if(id==3){
    vec3 R=reflect(-v,n);
    float reflection=texture(noiseTex,R.xz*.06).r;
    col=mix(col*.35,vec3(.59,.73,.77),.13+.42*reflection*reflection+.31*max(0.,R.y));
    if(mat.z>.5){
       col=vec3(.055,.132,.158)+vec3(.26,.33,.385)*(smoothstep(-.02,.43,R.y)+.33*reflection);
       col+=.095*smoothstep(.62,.96,reflection);
    }
    spec=.8; geo=.34;
 }else if(id==4){
    vec2 c=abs(fract(vec2(uv.x+uv.y,uv.x-uv.y)*5.)-.5);
    if(min(c.x,c.y)>.036+.00198*len && axis.y<.2)discard;
    col*=.54+cells.g*.7;
 }else if(id==5){
    float knot=texture(noiseTex,tex*vec2(.036,.31)).g;
    col*=.74+.52*knot;
    col*=1.-.47*smoothstep(.44,.49,abs(fract(uv.y*5.)-.5));
 }else if(id==6){
    col*=.79+.53*(.5+.5*sin(uv.x*46.));
 }else if(id==7 || id==8){
    geo=id==7?1.85:1.+.56*sin(tm*6.);
    spec=0.;
 }else if(id==9){
    vec2 dist=abs(fract(uv*vec2(7.,11.))-.5);
    col+=.13*(1.-smoothstep(.10,.20,dist.x*.42+dist.y));
 }else if(id==10){
    vec2 e=q.xz;
    float ring=abs(length(e)-.407);
    bool crossbar=abs(e.y)<.027 && abs(e.x)<.179;
    bool post=abs(abs(e.x)-.136)<.032 && abs(e.y)<.238;
    if(post||crossbar||ring<.016)col=vec3(.981,.837,.494);
    if(abs(e.x)>.481||abs(e.y)>.481)col=vec3(.91,.68,.12);
    spec=.06;
 }else if(id==11){
    float f=abs(fract(uv.x*2.56)-.5);
    col*=.84+.28*smoothstep(.0,.24,f);
    col*=1.-.54*smoothstep(.46,.49,f);
 }else if(id>=20){
    float y=float(id-20);
    vec2 st=vec2(.5+q.x*sign(u.z),(.5-q.y+y)/16.);
    float mask=abs(u.z)>.2?texture(stencil,st).r:0.;
    col=mix(col,vec3(1.,.925,.722),mask);
    geo=.54*mask;spec=.1;
 }
 float humidity=clamp(.49*rust+.51*drip,.0,1.);
 if((id<7||id>=9) && id!=3){
    float scratch=.64*rust+.32*drip+.23*wear;
    col=mix(col,vec3(.39,.23,.13),smoothstep(.686,.895,scratch)*.69);
    col+=wear*.055;
    col*=.73+.41*humidity+.19*cells.g;
 }
 vec3 sun=normalize(vec3(.49,.56,-.86));
 float tunnel=(1.-smoothstep(18.,22.,abs(P.x)))*(1.-smoothstep(2.31,2.62,abs(P.z-33.)))*(1.-smoothstep(4.70,5.09,P.y));
 vec3 room=vec3(abs(abs(P.x)-35.),abs(P.z-19.),P.y);
 float roof=(1.-smoothstep(5.98,7.21,room.x))*(1.-smoothstep(4.1,5.35,room.y))*(1.-smoothstep(7.54,7.95,room.z));
 float indoor=max(roof,tunnel);
 vec3 light=vec3(.76,.847,.92)*(.75+.18*n.y)+vec3(1.26,1.09,.82)*max(dot(n,sun),0.);
 float distLamp=length(vec3(mod(P.x+2.5,5.)-2.5,P.y-4.36,P.z-33.));
 float pool=1./(1.+distLamp*distLamp*.52);
 float flicker=.94+.06*sin(tm*20.)-.33*step(.965,sin(3.42*tm+floor(.2*P.x)))*sin(tm*91.);
 vec3 strip=mix(vec3(.60,.91,1.),vec3(1.,.47,.10),step(.55,fract((P.x+2.5)/10.)))*(power>.5?1.1:flicker*.75);
 if(id==8 && tunnel>.5 && power>.5)col=vec3(.14,.79,.31);
 vec3 indoorTint=mix(vec3(.77,.92,1.)*(.62+.31*n.y)+vec3(.34,.43,.51)*smoothstep(5.,7.61,P.y),
             vec3(.23,.31,.37)+strip*pool*4.,tunnel);
 light=mix(light,indoorTint,indoor);
 vec3 h=normalize(v+sun);
 float glint=pow(max(0.,dot(n,h)),52.);
 float rim=pow(1.-max(0.,dot(n,v)),4.);
 if(n.y>.6 && P.y<5.05) {
     vec2 rel=P.xz-focusHero.xz;
     float avatar=exp(-4.*dot(rel,rel))*smoothstep(-1.,.01,focusHero.y)*(1.-smoothstep(1.,1.8,abs(P.y-focusHero.y)));
     float wallShade=exp(-1.2*abs(P.z-33.+sign(33.-P.z)*2.28))*tunnel;
     float edgeShade=exp(-1.65*min(abs(room.x-6.42),abs(room.y-4.8)))*roof;
     vec2 skid=(P.xz+vec2(34.53,31.8))*vec2(.51,.9);
     light*=1.-.51*avatar;
     light*=1.-.52*wallShade-.57*edgeShade;
     light*=1.-.67*exp(-dot(skid,skid))*(1.-smoothstep(3.31,3.5,P.y))*(1.-smoothstep(.04,.66,evac));
 }
 vec3 rgb=col*(light+geo)+spec*(1.-indoor)*(.58*rim+2.*glint)*vec3(1.,.941,.886);
 vec3 f=flare-P;
 rgb+=vec3(1.,.218,.074)*(.14+.9*max(dot(n,normalize(f)),0.))*1.64/(1.+dot(f,f)*.95);
 rgb=mix(rgb,vec3(.52,.61,.66),1.-exp(-.0051*len-.000065*len*len));
 o=vec4(rgb,1.);
}
