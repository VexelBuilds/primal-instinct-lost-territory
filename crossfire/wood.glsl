#version 330
uniform mat4 vp; uniform float tm;
in vec3 p,n,center,vel,om;in float start,variation;
out vec3 N,P,lc;out float wood;
void main(){
 float dt=max(0.,tm-start);
 float angle=length(om)*dt;
 vec3 a=normalize(om);
 vec3 r=p*cos(angle)+(1.-cos(angle))*dot(a,p)*a+cross(a,p)*sin(angle);
 N=n*cos(angle)+(1.-cos(angle))*dot(a,n)*a+cross(a,n)*sin(angle);
 P=r+center+dt*(vel-vec3(0.,4.9*dt,0.));
 lc=p;wood=variation;gl_Position=vp*vec4(P,1.);
 if(variation>2.&&tm<start)gl_Position=vec4(2.,2.,2.,1.);
}
