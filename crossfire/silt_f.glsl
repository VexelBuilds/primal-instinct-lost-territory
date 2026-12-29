#version 330
in vec3 P,N;
in float shade;
uniform vec3 cam,swimmer;
uniform sampler2D sand,grain;
out vec4 o;
float grainAt(vec2 p){return textureLod(grain,p/512.,0.).r-.5;}
void main(){
    if(P.y>-.004)discard;
    vec2 q=P.xz;
    float patchiness=grainAt(q*.42)+grainAt(q*.091)*.64;
    float eddy=grainAt(q*1.6)+.4*grainAt(q*4.);
    vec4 grit=texture(sand,q*.36);
    vec4 clast=texture(sand,q.yx*.13);
    vec2 bend=vec2(.74,.66);
    float phi=dot(q,bend)*24.+sin(q.y*3.+q.x*2.)*1.7+eddy*.62;
    float ripple=smoothstep(-.42,.35,patchiness);
    vec3 n=normalize(N+vec3(grit.g-.5,0.,grit.b-.5)*.85+vec3(.4,0.,.33)*cos(phi)*ripple);
    float sun=max(0.,dot(n,normalize(vec3(.39,.88,-.58))));
    float shelf=smoothstep(.2,.94,normalize(N).y);
    vec3 clay=mix(vec3(.28,.263,.192),vec3(.78,.703,.51),.56+patchiness*.63+eddy*.21);
    vec3 base=mix(vec3(.24,.254,.211),clay,shelf);
    base*=.36+grit.r*.88+clast.r*.51+eddy*.138+.112*sin(phi)*ripple;
    float bank=smoothstep(.17,.68,eddy-patchiness*.63+.17*clast.a);
    base=mix(base,vec3(.173,.233,.099)*(.39+grit.r),bank*.86);
    float shadow=exp(-.52*dot(swimmer.xz-q,swimmer.xz-q)-.55*abs(swimmer.y-P.y));
    base*=1.-min(.79,shade)*(1.-smoothstep(19.,28.,distance(cam,P)));
    o=vec4(base*(.52+.65*sun)*(1.-.66*shadow),1.);
}
