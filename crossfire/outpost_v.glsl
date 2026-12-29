#version 330
uniform mat4 vp;
uniform float tm,evac;
in vec3 p,n,at,ex,ey,ez,paint,data;
out vec3 P,N,q,u;
flat out vec3 dyes,mat,scale;
void main(){
 mat3 axes=mat3(ex,ey,ez);
 scale=vec3(length(ex),length(ey),length(ez));
 P=axes*p+at;
 N=normalize(axes*(n/scale));
 q=p;u=n;mat=data;dyes=paint;
 if(data.z>3.5){
    vec2 delta=at.xz+vec2(35.,31.8);
    float a=mod(dot(delta,vec2(3.6,1.28))+tm*(1.17+data.y*.25),6.283);
    mat2 spin=mat2(cos(a),sin(a),-sin(a),cos(a));
    float s=fract(tm*.64+length(delta)*.71);
    float wash=(.12+.88*smoothstep(.0,.14,evac))*(1.-smoothstep(.46,.91,evac));
    vec2 xz=spin*normalize(delta)*(2.62+5.21*s);
    P.xz+=xz-delta;
    P.y+=.04+wash*sin(s*3.14)*(.42+.124*length(delta));
    N.xz=spin*N.xz;
 }else if(data.z>0.5) {
    float a=mod(tm*(19.+evac*17.),6.283);
    mat2 rotor=mat2(cos(a),sin(a),-sin(a),cos(a));
    if(data.z>2.5){P.xy=rotor*(P.xy-vec2(-41.,5.85))+vec2(-41.,5.85);N.xy=rotor*N.xy;}
    else if(data.z>1.5){P.xz=rotor*(P.xz-vec2(-34.67,-31.8))+vec2(-34.67,-31.8);N.xz=rotor*N.xz;}
    P.y+=.011*sin(15.*tm)+evac*(7.6+evac*2.4);
    P.x+=evac*evac*1.72;
 }
 gl_Position=vp*vec4(P,1.);
}
