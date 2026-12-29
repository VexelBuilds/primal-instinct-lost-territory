#version 330
in vec3 v;
in vec4 flow;
in vec2 shape;
out vec3 P;
out vec4 uv;
out vec2 scale;
uniform float tm;
uniform mat4 vp;
void main(){
    uv=flow;
    scale=shape;
    P=v;
    P.xz+=flow.w*(.026+.035*shape.y)*vec2(sin(flow.x*7.4+flow.y*23.-tm*20.),cos(flow.y*41.-tm*38.+shape.y));
    gl_Position=vp*vec4(P,1.);
}
