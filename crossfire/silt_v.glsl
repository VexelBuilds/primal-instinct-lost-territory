#version 330
uniform mat4 vp;
in vec3 point0,slope;
in float occlusion;
out float shade;
out vec3 P,N;
void main(){
    P=point0;
    N=slope;
    shade=occlusion;
    gl_Position=vp*vec4(P,1.);
}
