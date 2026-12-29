#version 330
in vec2 uv;
flat in vec3 tag;
out vec4 o;
void main(){
    vec3 c=mix(vec3(1.,.317,.04)*tag.z,vec3(.12,1.,.526),smoothstep(.981,1.,tag.x));
    float r=length(uv);
    float bloom=(.58*exp(-5.*r)+.093*exp(-16.*abs(uv.y)-2.4*abs(uv.x)))*(1.-smoothstep(.66,.99,r));
    o=vec4(c*bloom*tag.y,0.);
}
