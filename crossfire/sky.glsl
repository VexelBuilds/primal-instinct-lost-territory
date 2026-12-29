#version 330
uniform sampler2D noiseTex;
uniform mat4 iv;
uniform float t,f,storm;
in vec2 tc;out vec4 o;
float n(vec2 p){return texture(noiseTex,p/512.).x-.5;}
float oct(vec2 p){return n(p)+.59*n(p*2.35)+.33*n(p*5.82)+.19*n(p*11.23);}
void main(){
    vec3 dir=normalize((iv*vec4((tc-.5)*vec2(1.,.5625)/f,-1,0)).xyz);
    vec2 uv=dir.xz*4.12/(.24+max(0.,dir.y));
    float a=oct(uv+vec2(.018*t,0.))+.20*oct(uv*7.7);
    vec3 sun=normalize(vec3(.49,.56,-.86));
    float d=length(dir-sun);
    vec3 cloud=mix(vec3(.245,.337,.456),vec3(.913,.904,.868),.54+.44*a);
    cloud=mix(vec3(.68,.74,.76),cloud,smoothstep(.01,.67,dir.y));
    vec3 c=vec3(1.,.79,.48)*(.78*exp(-9.*d)+2.*exp(-75.*d))+mix(cloud,vec3(1.,.83,.625),.73*exp(-2.9*d));
    float billow=oct(uv*2.42+vec2(.033*t,0.));
    // Divide thin veils from dense cloud banks with a sunlit upper edge.
    float mass=.64*a+.36*billow;
    float cover=smoothstep(-.24,.33,mass);
    float silver=cover*(1.-cover)*4.*exp(-1.95*d);
    float height=smoothstep(.018,.51,dir.y);
    c+=height*(vec3(.096*billow+.084*a)+vec3(.26,.19,.104)*silver
            -vec3(.177,.115,.058)*(1.-cover)-vec3(.102,.095,.08)*cover);
    c+=vec3(.107,.063,.037)*exp(-abs(dir.y)*18.)*exp(-.72*d);
    c=mix(c,c*vec3(.64,.71,.82)-.12*max(0.,billow),storm*.91);
    c+=vec3(1.,.87,.53)*exp(-157.*d)*(1.-storm);
    o=vec4(c,1.);
}
