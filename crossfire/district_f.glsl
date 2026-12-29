#version 330
in vec3 P,N,q,u;
flat in vec3 dyes,mat,scale;
uniform sampler2D noiseTex,stencil,contact;
uniform vec3 cam,flare,base,lamps,dims;
uniform float tm;
out vec4 o;
#include sight
uniform vec2 hearths;
float emberHash(vec2 p) {
 vec3 r=fract(p.xyx*vec3(.1031,.1030,.0973));
 r+=dot(r,r.yzx+33.33);
 return fract((r.x+r.y)*r.z);
}
float swirl(vec2 p) {
 vec2 i=floor(p),f=fract(p);
 f=f*f*(3.-2.*f);
 return mix(mix(emberHash(i),emberHash(i+vec2(1,0)),f.x),
            mix(emberHash(i+vec2(0,1)),emberHash(i+1.),f.x),f.y);
}
// Two independent depths let the flame tips curl around the charred wood.
vec3 flame(vec2 st,float t,bool front) {
 float x=st.x,y=st.y+.5;
 vec2 p=vec2(x*10.5,2.6*y-1.75*t);
 float wind=swirl(p*.78+vec2(t*.45,3.))-.5;
 p.x+=wind*(.95+y*3.46)+.185*sin(y*19.-t*6.+x*17.);
 float f=.55*swirl(p)+.29*swirl(p*2.17+vec2(0.,-.72*t))+.16*swirl(p*4.73);
 float taper=abs(2.*x+.28*y*wind);
 float plume=(.61+.39*sin(38.*x+4.*wind+1.5))*max(0.,1.-taper);
 float hot=.295+.457*plume+1.08*(f-.42)-y-.78*taper*taper;
 if(front)hot-=.175+.23*abs(sin(22.*x));
 hot=min(hot,3.*(.979-y));
 vec2 flow=vec2(x*15.+.31*sin(y*8.-t*5.),y*5.-3.1*t);
 vec2 cell=fract(flow)-.5;
 float seed=emberHash(floor(flow));
 float spark=step(.847,seed)*(1.-smoothstep(.032,.117,length(cell*vec2(1.41,.64))))*
             smoothstep(.18,.41,y)*(1.-smoothstep(.78,.98,y));
 if(hot<.001 && spark<.02) discard;
 vec3 fire=mix(vec3(.53,.071,.01),vec3(1.69,.33,.028),smoothstep(0.,.052,hot));
 fire=mix(fire,vec3(2.28,.86,.125),smoothstep(.041,.226,hot));
 fire=mix(fire,vec3(2.72,1.62,.615),smoothstep(.178,.477,hot));
 return max(fire,vec3(2.52,1.25,.22)*spark);
}

void main(){
 clearSight(P);
 int id=int(mat.x+.5);
 if(id==13||id==16){
   if(u.z<.99)discard;
   vec3 fire=flame(q.xy,tm+sign(P.x-base.x)*9.3+(id==16?37.:0.),id==16);
   o=vec4(mix(fire,vec3(.52,.61,.66),1.-exp(-.007*length(cam-P))),1.);
   return;
 }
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
 float spec=.16;
 float geo=0.;
 vec3 S=P-base;
 float len=length(cam-P);
 if(id==2) {
   float line=abs(fract((uv.x-uv.y)*1.9)-.5);
   col=mix(vec3(.08,.07,.07),col,smoothstep(.24,.26,line));
 }else if(id==3){
   vec3 R=reflect(-v,n);
   float reflection=texture(noiseTex,R.xz*.06).r;
   col=mix(col*.35,vec3(.59,.73,.77),.07+.36*reflection*reflection+.3*max(0.,R.y));
   float streaks=smoothstep(.43,.82,drip*.57+cells.g*.25+rust*.18);
   float horizon=smoothstep(-.23,.56,R.y+.29*(reflection-.53));
   col=mix(col,vec3(.072,.135,.131),.59-.47*horizon);
   col+=vec3(.32,.39,.42)*horizon*(.59+.37*reflection);
   col+=.09*streaks+.12*wear;
   spec=.74; geo=.32;
 }else if(id==4){
   vec2 c=abs(fract(vec2(uv.x+uv.y,uv.x-uv.y)*4.)-.5);
   if(min(c.x,c.y)>.048+.0019*len&&axis.y<.2)discard;
 }else if(id==5){
   float knot=texture(noiseTex,tex*vec2(.036,.31)).g;
   col*=.74+.52*knot;
   col*=1.-.47*smoothstep(.44,.49,abs(fract(uv.y*4.)-.5));
 }else if(id==6){
   col*=.8+.49*(.5+.5*sin(uv.x*46.));
 }else if(id==7||id==8){
   geo=id==7?1.96:(1.33+.85*sin(tm*6.))*(1.-.84*smoothstep(.87,.97,sin(tm*17.9+base.x)*sin(tm*3.71)));
   spec=0.;
 }else if(id==9){
   vec2 coords=q.xy;
   float radius=length(coords),ring=abs(fract(radius*7.)-.5);
   float angle=atan(coords.y,coords.x)-tm*2.;
   col=mix(col*.13,col,smoothstep(.45,.475,ring)+.64*pow(max(cos(angle),0.),14.)+.58*step(.966,texture(noiseTex,floor(coords*44.)/512.).x));
   geo=1.44;
 }else if(id==12){
   vec2 lines=abs(fract(uv*.46)-.5);
   col*=1.-.28*smoothstep(.491,.499,max(lines.x,lines.y));
   col*=.9+texture(noiseTex,tex*.018).r*.15;
 }else if(id==14){
   vec2 bark=vec2(r.y*7.,(r.z+r.x)*36.)+mat.y*113.;
   float grain=swirl(bark)+.31*swirl(bark*3.7);
   float crack=1.-smoothstep(.012,.083,abs(grain-.58));
   float heat=smoothstep(.31,.89,swirl(P.xy*8.+P.z)+.19*sin(tm*4.6+31.*P.x));
   col=vec3(.048,.026,.018)*(.57+grain);
   col+=vec3(1.28,.179,.016)*heat*(.079+crack*crack);
   geo=.66;spec=0.;
 }else if(id==15){
   float face=texture(noiseTex,tex*.33).r;
   col*=.41+.48*cells.g+.47*face;
   col*=.86+.29*smoothstep(.46,.61,rust+face*.18);
   col+=.14*wear*(.1+face);
   spec=.054;
 }else if(id>=20){
   float y=float(id-20);
   vec2 st=vec2(.5+q.x*sign(u.z),(.5-q.y+y)/16.);
   float mask=abs(u.z)>.2?texture(stencil,st).r:0.;
   col=mix(col,vec3(1.,.954,.775),mask);
   geo=.64*mask;spec=.1;
 }
 if((id<7||id>=10)&&id!=3&&id!=14&&id!=15){
   float scratch=.64*rust+.32*drip+.23*wear;
   col=mix(col,vec3(.39,.23,.13),smoothstep(.68,.90,scratch)*.58);
   float pitting=smoothstep(.54,.79,cells.z*.42+rust*.29+drip*.29+.21*wear);
   float foot=1.-smoothstep(.02,.6,S.y+.09*cells.g);
   float trail=smoothstep(.52,.74,.53*drip+.34*rust+.13*cells.r);
   col*=1.-.15*trail-.31*foot;
   col=mix(col,vec3(.273,.144,.064)*(.61+.81*cells.g),pitting*.53);
   col+=wear*(.04+.12*step(.54,cells.y));
   col*=.73+.2*rust+.21*drip+.19*cells.g;
 }
 vec3 sun=normalize(vec3(.49,.56,-.86));
 vec3 light=vec3(.76,.847,.92)*(.75+.18*n.y)+vec3(1.26,1.09,.82)*max(dot(n,sun),0.);
 vec2 inner=dims.xz-abs(S.xz);
 float inward=1.-smoothstep(-.17,.12,dot(n.xz,S.xz));
 float cover=1.-smoothstep(-.01,.19,S.y-dims.y);
 float indoor=cover*smoothstep(-.27,.26,min(inner.x,inner.y)+inward*.24-.12);
 vec3 h=normalize(v+sun);
 float glint=pow(max(0.,dot(n,h)),52.);
 float rim=pow(1.-max(0.,dot(n,v)),4.);
 vec3 bulb=vec3(dims.x*.47-abs(S.x),dims.y-.32-S.y,mod(S.z+dims.z*.285,dims.z*.57)-dims.z*.285);
 float lux=(.26+.85*max(dot(normalize(bulb),n),0.))/(1.+dot(bulb,bulb)*.18);
 vec3 soft=vec3(.4,.49,.54)*(.79+.24*n.y)+lamps*(.238+1.28*lux);
 soft*=.82+.18*smoothstep(.01,.68,S.y);
 soft+=vec3(.19,.275,.36)*pow(1.-smoothstep(.8,2.5,min(abs(S.x),abs(S.z))),2.);
 float pulse=smoothstep(.89,.98,sin(tm*21.7+base.z)*cos(tm*7.));
 soft*=1.-.29*pulse;
 light=mix(light,soft,indoor);
 if(n.y>.6&&S.y<.12){
   vec2 rel=P.xz-focusHero.xz;
   float avatar=exp(-4.*dot(rel,rel))*smoothstep(-1.,.01,focusHero.y)*(1.-smoothstep(1.,1.8,abs(P.y-focusHero.y)));
   float wall=exp(-2.38*min(abs(inner.x),abs(inner.y)))*smoothstep(1.38,2.3,min(abs(S.x),abs(S.z)));
   light*=1.-.59*avatar;
   light*=1.-.69*wall;
   vec2 g=S.xz/32.+.5;
   if(abs(S.x)<15.9)light*=1.-.76*texture(contact,g).r;
 }
 vec3 rgb=col*(light+geo)+spec*(1.-indoor)*(.58*rim+2.*glint)*vec3(1.,.941,.886);
 float lit=S.x<0.?hearths.x:hearths.y;
 if(lit>.5&&indoor>0.&&S.z<1.3){
   vec3 delta=vec3(4.92*sign(S.x),.69,-2.855)-S;
   float t=tm+sign(S.x)*9.3;
   float flicker=1.+.1*sin(7.8*t)+.078*sin(13.7*t)+.043*sin(24.3*t);
   float falloff=flicker/(.56+dot(delta,delta));
   float direct=.32+max(0.,dot(n,normalize(delta)));
   rgb+=vec3(1.,.355,.095)*falloff*indoor*direct*(.061+1.51*min(col,vec3(.68)));
 }
 vec3 f=flare-P;
 rgb+=vec3(1.,.218,.074)*(.14+.9*max(dot(n,normalize(f)),0.))*1.64/(1.+dot(f,f)*.95);
 rgb=mix(rgb,vec3(.52,.61,.66),1.-exp(-.0051*len-.000065*len*len));
 o=vec4(rgb,1.);
}
