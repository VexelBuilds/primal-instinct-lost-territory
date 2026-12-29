#version 330
#include guard
uniform mat4 vp,bones[72];
in vec3 v,vn; in vec2 uv; in vec4 vt,bone,weight;
out vec3 P,N,A,B,model;
out vec2 st;
uniform vec4 conditions;
void main(){
 ivec4 j=ivec4(bone);mat4 m=weight.x*bones[j.x]+weight.y*bones[j.y]+weight.z*bones[j.z]+weight.w*bones[j.w];
 vec3 skinPos=v*.0104;
 float rib=exp(-.9*pow(abs(skinPos.z-1.45),2.)-1.25*pow(abs(skinPos.y-3.68),2.));
 float breathe=sin(conditions.y*2.18)+.34*sin(conditions.y*4.36-.8);
 float thigh=exp(-2.6*skinPos.z*skinPos.z-1.18*pow(abs(skinPos.y-2.93),2.));
 float flex=sin(conditions.w+sign(v.x)*1.57)*conditions.z;
 vec3 muscle=v+vn*(rib*(1.56+1.25*breathe)+thigh*(1.26+.97*flex));
 P=(m*vec4(muscle,1)).xyz;N=normalize(mat3(m)*vn);
 A=normalize(mat3(m)*vt.xyz);B=normalize(cross(N,A)*vt.w);st=uv;model=v*.0104;
 P=guardSkin(P);
 gl_Position=vp*vec4(P,1);
}
