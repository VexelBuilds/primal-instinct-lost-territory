#version 330
#include air
in vec3 P;
in vec4 uv;
in vec2 scale;
out vec4 o;
void main(){
    if(P.y<0.)discard;
    float stage=scale.y;
    float speed=tm*(.91+.051*stage);
    float s=uv.x+stage*43.;
    float l=uv.y-speed;
    float warp=texture(noiseTex,vec2(s*6.,l*8.)/512.).y;
    s+=.13*(warp-.51)*uv.w;
    vec3 tendril=texture(noiseTex,vec2(s*12.,l*2.7)/512.).rgb;
    vec3 stream=texture(noiseTex,vec2(s*36.,l*10.2)/512.).rgb;
    vec3 drops=texture(noiseTex,vec2(s*61.,l*43.)/512.).rgb;
    float detail=tendril.x*.51+stream.y*.35+drops.z*.14;
    float spray=smoothstep(.21,.86,detail+.22*(warp-.5));
    float core=1.-smoothstep(.21,.53,abs(uv.z)+.21*(tendril.y-.5));
    float flow=min(1.,scale.x*.95+.4);
    float alpha=core*flow*(.08+.53*spray+.16*stream.r)*(1.-.19*uv.w);
    float rim=1.-smoothstep(.02,.27,abs(uv.y));
    float glint=rim*.71+pow(max(.0,tendril.y+.35*drops.r-.38),6.)*.44;
    vec3 c=mix(vec3(.28,.413,.482),vec3(.944,.989,1.07),spray*.91)+glint*vec3(.94,.81,.64);
    o=vec4(air(c,P),alpha);
}
