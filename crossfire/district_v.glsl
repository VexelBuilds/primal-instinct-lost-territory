#version 330
uniform mat4 vp;
uniform float tm;
uniform vec3 base,dims;
in vec3 p,n,at,ex,ey,ez,paint,data;
out vec3 P,N,q,u;
flat out vec3 dyes,mat,scale;
void main(){
 mat3 m=mat3(ex,ey,ez);
 scale=vec3(length(ex),length(ey),length(ez));
 if(data.z>2.5){
    // The moving receiver's panels follow the tangent plane of its paraboloid.
    vec2 radial=vec2(at.x,.70710678*(at.z-at.y+dims.y+3.7));
    float slope=.162*length(radial);
    vec2 a=normalize(radial);
    vec3 tx=vec3(a.y,.70710678*a.x,-.70710678*a.x);
    vec3 tz=normalize(vec3(a.x,.70710678*(slope-a.y),.70710678*(slope+a.y)));
    m=mat3(tx*scale.x,cross(tz,tx)*scale.y,tz*scale.z);
 }
 vec3 point=m*p+at;
 N=normalize(m*(n/scale));
 q=p;u=n;mat=data;dyes=paint;
 if(data.z > .5){
   float theta=tm*(data.z==2.?1.25:.48);
   mat2 spin=mat2(cos(theta),sin(theta),-sin(theta),cos(theta));
   point.xz=spin*point.xz;
   N.xz=spin*N.xz;
 }
 P=point+base;
 gl_Position=vp*vec4(P,1.);
}
