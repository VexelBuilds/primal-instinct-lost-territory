#version 330
uniform mat4 vp;
uniform vec3 cam,drive;
uniform float tm;
in vec3 pos;
in vec2 info;
out vec2 uv;
flat out vec3 tag;
void main(){
    int g=int(info.x+.1);
    vec3 p=pos;
    float live=g==1?drive.x:g==2?drive.y:drive.z;
    if(g==3)p.y+=(1.-live)*6.72;
    float fade=g==3?1.:smoothstep(.79,1.49,distance(pos.xz,cam.xz));
    vec3 eye=cam-p;
    p+=normalize(eye)*(g==3?.043:.158);
    vec3 side=normalize(cross(eye,vec3(0,1,0)));
    vec3 sky=normalize(cross(side,eye));
    uv=2.*vec2(gl_VertexID%2,gl_VertexID/2)-1.;
    p+=info.y*(uv.x*side+uv.y*sky);
    tag=vec3(live,fade,.82+.18*sin(tm*5.27+info.x));
    gl_Position=vp*vec4(p,1.);
}
