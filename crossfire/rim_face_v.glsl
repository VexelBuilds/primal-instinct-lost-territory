#version 330
in vec3 v,inward;
in vec4 bed;
out vec3 P,F;
out vec4 info;
uniform mat4 vp;
void main(){
    P=v;
    F=inward;
    info=bed;
    gl_Position=vp*vec4(P,1.);
}
