#version 330
in vec3 pt,slope;
in float lane;
out float road;
uniform mat4 vp;
out vec3 P,N;
out float ao;
void main(){
    P=pt;road=lane;
    N=normalize(vec3(slope.x,1.,slope.y));
    ao=slope.z;
    gl_Position=vp*vec4(P,1.);
}
