#version 330
#include air
in vec3 P;
in vec3 albedo;
in vec2 edge;
out vec4 o;
void main(){
    if(P.y>18.3&&P.z< -54.)discard;
    if(P.z> -36.35 || abs(P.x)>30. || P.z< -73.2 || P.y > 1. + 3.9*min(30.-abs(P.x),73.2+P.z))discard;
    vec3 n=normalize(cross(dFdx(P),dFdy(P)));
    vec2 uv=P.xz+P.yy*vec2(.614,.829);
    vec3 fleck=texture(noiseTex,uv*.036).rgb;
    vec3 patch=texture(noiseTex,uv*.0104).rgb;
    float crown=step(2.34,edge.y);
    if(crown>.5){
        float d=patch.x*.36+fleck.z*.41+texture(noiseTex,uv*.0026).b*.23;
        if(d<.01+edge.x*.76)discard;
    }else if(edge.y>0.){
        float slash=texture(noiseTex,vec2(edge.x*62.,dot(P.xz,vec2(.022,.037)))/512.).x;
        if(slash<.058&&edge.x>.71&&patch.r>.74)discard;
    }
    if(n.y<0.)n=-n;
    float h=max(0.,dot(sun,n));
    float g=texture(noiseTex,uv*.093).r;
    vec3 color=albedo*(.46+.86*h+.25*g+.33*fleck.r+.32*patch.z);
    color*=mix(1.,.56+.61*patch.r,crown);
    color+=vec3(.169,.16,.11)*pow(h,7.)*patch.g;
    o=vec4(air(color,P),1.);
}
