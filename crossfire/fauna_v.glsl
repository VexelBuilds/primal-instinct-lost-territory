#version 330
#include guard
uniform mat4 vp, joints[32];
in vec3 point0, normal0, pigment;
in vec4 key;
out vec3 P,N,base,local,ori;
uniform vec3 climate,vitality;
uniform vec3 marks;
uniform float size;
out vec2 uv;
flat out int mat;
void main(){
 int k=int(key.y);
 mat4 J=mix(1.,0.,fract(key.y))*joints[k]+fract(key.y)*joints[k+1];
 vec3 p=point0;
 // Recess the two cheek scutes into the maxilla below the orbital ridge.
 if(marks.z>.5 && key.x==1. && k==5){
    float scute=smoothstep(1.065,1.104,p.z)*(1.-smoothstep(1.154,1.20,p.z));
    scute*=1.-smoothstep(1.445,1.484,p.y);
    p.x*=1.-.19*scute;
 }
 float breathing=sin(climate.x*(1.72+1.21/(size+.29))+.7*vitality.z);
 float chest=exp(-3.*dot(p.yz/size-vec2(.97,.22),p.yz/size-vec2(.97,.22)));
 p.x*=1.+vitality.x*chest*(.026*breathing+.013*vitality.y);
 P=(J*vec4(p,1.)).xyz;
 N=normalize(mat3(J)*normal0);
 local=point0;ori=normal0;
 base=pigment;
 mat=int(key.x);uv=key.zw;
 P=guardSkin(P);
 gl_Position=vp*vec4(P,1.);
}
