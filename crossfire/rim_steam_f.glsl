#version 330
#include air
in vec3 P;
in vec2 uv;
in float alpha,phase;
out vec4 o;
void main(){
    float turb=texture(noiseTex,(uv*3.2+vec2(phase,phase*2.))/512.).r;
    float d=dot(uv,uv);
    float coverage=(1.-smoothstep(.0,.93,d))*(.37+1.26*turb);
    o=vec4(air(vec3(.871,.956,1.03),P),alpha*coverage);
}
