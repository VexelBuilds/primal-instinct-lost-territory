#version 330
uniform mat4 vp;
uniform float tm;
in vec2 uv;
in vec4 plant,blade;
out vec2 st;
out vec3 P,N;
out vec2 dye;
void main(){
    float u=uv.x,r=uv.y,az=plant.z,l=plant.w;
    vec3 a=vec3(cos(az),0.,sin(az)),b=vec3(-a.z,0.,a.x);
    float phase=plant.x*.86+plant.y*.72+tm*2.43;
    float slope=.41+blade.x*.88+.057*sin(phase);
    float w=blade.y*pow(max(.001,sin(pow(u,1.39)*3.141593)),.743);
    vec3 side=b+vec3(0.,sin(az+u*2.51)*.397,0.);
    vec3 dir=a*slope*u+vec3(0.,1.17-.871*slope*u,0.);
    P=vec3(plant.x,-.023,plant.y)+(dir*u+side*w*r)*l;
    P.y+=abs(r)*w*l*.178;
    P.x+=.04*l*sin(phase+1.4*u)*u*u;
    N=normalize(cross(side+vec3(0.,.178*sign(r),0.),dir+a*slope*u-vec3(0.,.871*slope*u,0.)));
    st=uv;dye=blade.zw;
    gl_Position=vp*vec4(P,1.);
}
