uniform vec3 cam;
uniform sampler2D noiseTex;
uniform float tm;
const vec3 sun=vec3(.426,.488,-.762);
vec3 air(vec3 c,vec3 p){
    vec3 ray=p-cam;
    float q=length(ray);
    vec3 v=ray/q;
    float s=max(0.,dot(v,sun));
    vec3 color=vec3(.485,.567,.614)+vec3(.43,.272,.134)*pow(s,9.);
    float lake=smoothstep(.0,24.,q)*(1.-smoothstep(-.5,10.,p.y));
    float m=texture(noiseTex,(p.xz+p.yy*vec2(.4,.2)-vec2(.26*tm,0.))*.00026).g;
    float haze=.0046*q+.000044*q*q+.41*lake*(.53+.76*m);
    return mix(c,color,1.-exp(-haze))+vec3(.39,.235,.09)*pow(s,64.);
}
