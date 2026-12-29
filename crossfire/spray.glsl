#version 330
in vec3 center,speed;in vec2 size;in vec4 color;
uniform mat4 vp;uniform float fl,width;
out vec2 local;out vec4 col;out float kind;
void main(){
 vec4 a=vp*vec4(center,1.);
 vec4 b=vp*vec4(center+speed*max(0.,size.y),1.);
 vec2 dir=(b.xy/b.w-a.xy/a.w)*vec2(.5,.28125)*width;
 float len=length(dir);
 vec2 axis=len<1e-4?vec2(1,0):dir/len;vec2 n=vec2(-axis.y,axis.x);
 float scale=width/1920.;
 float rad=size.x*fl*width/max(.1,a.w);float r=max(rad,.63*max(.89,scale));
 vec2 uv=vec2(gl_VertexID%2,gl_VertexID/2)*2.-1.;
 vec2 offset=(uv.x*axis*(r+len*.5)+uv.y*n*r)*vec2(2.,3.55555556)/width;
 gl_Position=a+vec4(offset*a.w,0,0);
 if(a.w<.13)gl_Position=vec4(3.,3.,3.,1.);
 local=uv;col=color;col.a*=min(1.,rad/r);kind=size.y;
}
