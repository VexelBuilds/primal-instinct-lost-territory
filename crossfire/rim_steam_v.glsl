#version 330
in vec3 v,particle;
out vec3 P;
out vec2 uv;
out float alpha,phase;
uniform float tm;
uniform mat4 vp;
uniform vec3 cam;
void main(){
    float size=particle.x;
    float cat=particle.y;
    float seed=particle.z;
    float rate=cat<.5?.96:cat<1.5?.57:cat<2.5?.177:1.64;
    float a=fract(seed+tm*rate*(.79+seed*.33));
    phase=seed*84.+a*.49;
    uv=vec2(gl_VertexID%2,gl_VertexID/2)*2.-1.;
    P=v+vec3((seed-.43)*1.45*a, size*a*.96,seed*.53*a);
    P.xz+=vec2(.21,.09)*sin(tm*1.28+v.x*.79)*a*size;
    alpha=(cat<.5?.184:cat<1.5?.114:cat<2.5?.061:.69)*sin(a*3.14159);
    if(cat>2.5){
        P.y+=2.7*a*(1.-a);
        P.z+=(.73+.47*seed)*a;
        P.x+=(seed-.5)*.93*a;
    }else{
        size*=.51+.74*a;
        alpha*=smoothstep(.37,2.14,distance(cam,P));
    }
    gl_Position=vp*vec4(P,1.);
    gl_Position.xy+=uv*size*vec2(1.52,2.78);
}
