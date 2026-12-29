#version 330
in vec2 q;
in vec4 pos;
in vec4 span;
uniform mat4 vp;
uniform sampler2D landBed,coastBed;
uniform vec2 grid;
out vec2 offset;
out float opacity;
void main(){
    vec2 right=vec2(pos.w,-span.x);
    vec2 ahead=vec2(span.x,pos.w);
    vec2 xz=pos.xz + q.x*span.y*right + q.y*span.z*ahead;
    vec2 uv=((xz+grid.x)*4.+.5)/grid.y;
    float y=(max(abs(xz.x),abs(xz.y))>56.?textureLod(coastBed,xz/float(textureSize(coastBed,0).x)+.5,0.).r:textureLod(landBed,uv,0.).r);
    y=max(0.,y)+.025;
    if(max(abs(xz.x),abs(xz.y)) > float(textureSize(coastBed,0).x)*.5-1.) y=max(0.,pos.y)+.032;
    if(pos.y>5.83 && pos.y-y>2.7)y=pos.y+.02;
    gl_Position=vp*vec4(xz.x,y,xz.y,1.);
    offset=q;
    opacity=span.w;
}
