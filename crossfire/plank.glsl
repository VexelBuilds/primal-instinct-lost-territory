#version 330
uniform sampler2D noiseTex;
uniform vec3 fl;
in vec3 N,P,lc;in float wood;
out vec4 o;
float noi(vec2 p){return texture(noiseTex,p/512.).x-.5;}
#include sight
void main(){
    clearSight(P);
 if(P.y<-.01)discard;
 vec2 u=vec2(lc.x+lc.z,lc.y);
 bool post=wood>1.;
 if(!post)u=u.yx;
 float w=fract(wood);u+=w*11.;
 u.x+=noi(u*vec2(4.,2.))*.012;
 float f=noi(u*vec2(26.,1.3))*.41+noi(u*vec2(105.,3.))*.29+noi(u*vec2(421.,19.))*.43+noi(u*vec2(860.,120.))*.4;
 float grain=clamp(.76+f+.20*w,.24,1.5);
 vec3 base=vec3(.276,.189,.122);
 base=mix(base,vec3(.395,.31,.249),smoothstep(-.42,.33,noi(19.*u)));
 if(wood>2.)base*=vec3(1.34,1.30,1.3);
 vec3 lig=normalize(vec3(.42,.78,-.62));
 float facing=dot(N,lig);
 float b=(.4+.28*max(N.y,0.)+.2*(.5-.5*N.x)+.92*max(0.,facing))*(.95+.15*w);
 float edge=smoothstep(.69,1.1,P.y);
 vec3 delta=fl-P;
 vec3 color=base*grain*b*(.66+.36*edge);
 color+=vec3(.61,.121,.031)*(.18+.74*max(0.,dot(normalize(delta),N)))*grain/(1.+dot(delta,delta)*5.);
 color+=vec3(.28,.28,.26)*smoothstep(.25,.64,f)*max(0.,N.y+.15);
 o=vec4(color,1.);
}
