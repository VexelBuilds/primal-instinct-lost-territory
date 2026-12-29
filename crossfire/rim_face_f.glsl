#version 330
#include air
uniform sampler2D rockTex;
uniform vec3 flare;
in vec3 P,F;
in vec4 info;
out vec4 o;
void main(){
    if(P.z> -36.35 || abs(P.x)>30. || P.z< -73.2 || P.y > 1. + 3.9*min(30.-abs(P.x),73.2+P.z))discard;
    if(P.y<-.045)discard;
    vec3 v=normalize(cam-P);
    vec3 n=normalize(cross(dFdx(P),dFdy(P)));
    if(dot(v,n)<0.)n=-n;
    vec3 edge=vec3(F.z,0.,-F.x);
    vec2 uv=info.xy;
    vec4 cracks=texture(rockTex,uv*.057);
    vec4 chip=texture(rockTex,uv*.234+.413);
    vec4 grit=texture(rockTex,uv*.837);
    vec3 patina=texture(noiseTex,uv*vec2(.029,.0024)).rgb;
    float g=.57*cracks.b+.27*chip.b+.16*grit.b;
    vec2 slope=(cracks.xy-.5)*1.46+(chip.xy-.5)+.54*(grit.xy-.5);
    vec3 raw=mix(n,F,.29*(1.-abs(n.y)));
    vec3 N=normalize(raw+slope.x*edge+slope.y*vec3(0.,1.,0.));
    float seep=smoothstep(.24,.89,patina.x*.66+cracks.w*.62);
    float moss=smoothstep(.71,1.22,.61*info.w+.66*cracks.w+.54*chip.w+.29*grit.w+.39*N.y-.31);
    vec3 base=mix(vec3(.216,.232,.241),vec3(.344,.307,.258),smoothstep(.23,.71,cracks.w));
    base=mix(base,vec3(.16,.224,.094)*(.64+grit.w*.88),moss);
    base*=(.015+1.52*g)*(.49+.74*chip.b)*(.91+.14*patina.y)*(1.-seep*.32);
    float sky=.61+.46*N.y;
    float diff=max(0.,dot(N,sun));
    float high=smoothstep(.0,14.,P.y);
    float lit=.17*high+.83*smoothstep(.16,.88,info.w*.49+high*.33+cracks.w*.47);
    vec3 ambient=sky*vec3(.83,.914,1.04)+vec3(.1,.114,.119);
    float shelf=abs(fract(.53*P.y+.071*P.x+.16*cracks.w+.051*chip.g)-.5);
    float stratum=smoothstep(.38,.495,shelf);
    base*=.97+.19*chip.w-.36*stratum;
    base=mix(base,base*vec3(.47,.65,.68),.66*seep*smoothstep(.26,.75,cracks.w));
    base+=vec3(.068,.07,.066)*smoothstep(.63,.84,grit.g)*stratum;
    vec3 c=base*(ambient+lit*vec3(.93,.77,.57)*diff);
    float fres=pow(1.-max(0.,dot(v,N)),3.);
    float spec=max(0.,dot(N,normalize(sun+v)));
    c+=vec3(.67,.78,.89)*fres*(.051+.158*seep)*sky;
    c+=vec3(1.,.86,.61)*lit*(.17*pow(spec,14.)+.41*pow(spec,106.))*(.42+.78*seep);
    c*=info.z*(.81+.27*grit.b);
    vec3 toLight=flare-P;
    c+=vec3(1.,.181,.039)*(.21+.79*max(0.,dot(N,normalize(toLight))))/(1.+dot(toLight,toLight)*1.91);
    o=vec4(air(c,P),1.);
}
