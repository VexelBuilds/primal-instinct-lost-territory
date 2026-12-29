#version 330
uniform float immersed,missingDoor;
uniform vec3 cam,flare;
uniform vec4 dash;
uniform float activeCar,braking,damage,lights;
uniform sampler2D noiseTex,badges;
in vec3 P,N,tint,object;
in vec2 st;
flat in int kind;
out vec4 o;
#include sight
void main(){
 if(immersed<.5 && P.y<-.018)discard;
 if(missingDoor>.5 && object.x<-.73 && object.y>.71 && object.y<1.74 && abs(object.z)<.54)discard;
 clearSight(P);
 vec3 v=normalize(cam-P);
 vec3 n=normalize(N+vec3(.00001));
 if(dot(v,n)<0.)n=-n;
 vec3 s=normalize(vec3(.49,.56,-.86));
 vec2 local=object.xy+object.zy*vec2(.61,.12)+object.zx*vec2(-.09,.37);
 vec3 grain=texture(noiseTex,local*.29).rgb;
 vec3 weather=texture(noiseTex,local*.027).rgb;
 float speck=texture(noiseTex,local*.078).g;
 float grit=.38*weather.g+.32*speck+.3*grain.b;
 float splash=1.-smoothstep(.28,1.38,object.y-.46*(grit-.5));
 float rain=smoothstep(.68,.89,.58*grain.r+.42*speck);
 vec3 base=tint;
 float polish=kind==0?.25:kind==1?.36:kind==2?.53:kind==3?.16:kind==4?.79:.10;
 if(kind==30){
    vec2 u=(st-vec2(.297,.41))*vec2(2.5,1.);
    float r=length(u);
    float angle=atan(u.y,u.x);
    float line=abs(sin(5.*angle+.52*sin(27.*r)+.14*(grain.g-.5)))*r;
    float cracks=(1.-smoothstep(.002,.009,line))*smoothstep(.17,.51,damage);
    cracks+=.73*(1.-smoothstep(.001,.007,abs(r-.207-.026*sin(9.*angle)-.012*grain.g)))*smoothstep(.41,.69,damage);
    cracks=clamp(cracks*(1.-smoothstep(.12,.16+damage*.92,r)),0.,1.);
    float droplet=smoothstep(.74,.87,texture(noiseTex,st*vec2(.29,.166)+vec2(0.,dash.x*.011)).g)*dash.y;
    float glint=pow(max(0.,dot(reflect(-v,n),s)),94.);
    float rim=pow(1.-abs(dot(v,n)),2.);
    vec3 tintGlass=mix(vec3(.23,.373,.44),vec3(.76,.873,.87),weather.r+.25*droplet);
    float edge=1.-smoothstep(.0,.053,min(min(st.x,1.-st.x),min(st.y,1.-st.y)));
    o=vec4(tintGlass+(1.4*glint+.39*cracks+.17*droplet),clamp(.09+.21*rim+.4*droplet+.78*cracks+.43*glint+.19*edge,0.,.93));
    return;
 }
 if(kind>=10) {
    if(texture(badges,vec2(st.x,(float(kind-10)+st.y)*.0625)).r<.43)discard;
 }
 if(kind==9){
    vec2 cells=abs(fract(local*113.)-.5);
    base*=.57+.5*smoothstep(.12,.32,min(cells.x,cells.y));
 }
 if(kind==8)base*=.79+.3*grain.b;
 base*=.83+.17*grain.r+.15*weather.b;
 if(kind!=4 && (kind<5 || kind>7)) {
    float mud=clamp(splash*(.42+1.45*(grit-.48))+.14*smoothstep(.67,.80,grit),0.,1.);
    base=mix(base,vec3(.169,.119,.078)*(.41+1.1*weather.r+.5*grain.g),mud);
    base+=vec3(.18,.14,.112)*smoothstep(.77,.98,speck)*splash;
    if(kind==1)base=mix(base,vec3(.265,.233,.179),smoothstep(.749,.843,grit)*.91);
    polish*=1.-.69*mud;
 }
 if(kind==1||kind==2){
    float scratch=texture(noiseTex,vec2(local.x*.018,local.y*.41+local.x*.088)).y;
    float abrasion=smoothstep(.724,.85,scratch+.134*damage)*smoothstep(.41,.61,weather.x);
    base=mix(base,vec3(.49,.44,.36),abrasion*.71);
    polish*=1.+.63*dash.w;
 }
 if(kind==3)base*=1.-.28*dash.w;
 n=normalize(n+(grain-.5)*(kind==3?.341:.075)+.08*(weather-.5));
 float burn=damage*(.16+.81*smoothstep(.31,.67,grit));
 base*=1.-.67*burn;
 vec3 r=reflect(-v,n);
 float a=max(0.,dot(n,v));
 float sun=max(0.,dot(n,s));
 float rim=pow(1.-a,3.);
 float shine=pow(max(0.,dot(n,normalize(v+s))),76.);
 float sky=smoothstep(-.147,.57,r.y);
 float env=texture(noiseTex,r.xz*.037+.119*r.y).r;
 float windows=.11+.89*smoothstep(.2,.55,env);
 float ao=.51+.49*smoothstep(.05,.65,object.y);
 vec3 light=vec3(.657,.731,.812)*(.849+.27*n.y)+vec3(.98,.819,.596)*sun;
 vec3 rgb=base*light*ao;
 rgb+=vec3(.67,.83,1.)*(.46*sky*windows+.64*rim)*polish*ao;
 rgb+=vec3(1.,.892,.788)*(1.9*shine+.44*rain)*polish;
 if(kind==4)rgb=vec3(.19,.26,.31)+vec3(.36,.397,.46)*windows*sky;
 if(kind>=5 && kind<=7){
    float q=kind==5?1.6*lights:kind==6?.31+braking*1.09:.63;
    if(kind==7)q+=.1*dash.z;
    float lens=.88+.12*sin(278.*(local.x+local.y));
    rgb=tint*lens*((kind==5?.073+.27*activeCar*lights:.56)+activeCar*q)*(1.-.64*burn)+.27*shine;
    if(kind==5)rgb+=(1.-activeCar*lights)*vec3(.32,.37,.39)*(.53+.46*sky+.26*rim)*lens*(1.-burn);
 }
 vec3 f=flare-P;
 rgb+=vec3(1.,.203,.059)*(.21+.9*max(dot(n,normalize(f)),0.))/(1.+dot(f,f)*1.73);
 float d=length(cam-P);
 rgb=mix(rgb,vec3(.50,.59,.65),1.-exp(-.0053*d-.000055*d*d));
 o=vec4(rgb,1.);
}
