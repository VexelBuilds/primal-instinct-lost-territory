#version 330
in vec2 uv;
in float fade;
uniform float kind;
out vec4 o;
void main(){
    float rr=dot(uv,uv);
    if(rr>1.||fade<.01)discard;
    float rim=smoothstep(.31,.92,rr);
    float glint=exp(-14.*dot(uv-vec2(-.32,.48),uv-vec2(-.32,.48)));
    vec3 c=vec3(.48,.85,.91)+.65*rim+1.68*glint;
    float alpha=.1+.56*rim+.86*glint;
    if(kind>3.5){
        c=kind>4.5 ? vec3(1.,.92,.71) : vec3(.37,.29,.19);
        alpha=(1.-rr)*(1.-rr);
    }
    if(kind<.5){c=vec3(.86,1.,.81);alpha=1.-rr;}
    o=vec4(c,fade*alpha*(1.-smoothstep(.81,1.,rr)));
}
