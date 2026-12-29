#version 330
in vec2 offset;
in float opacity;
out vec4 o;
float toe(vec2 p,vec2 tip){
    float h=clamp(dot(p,tip)/dot(tip,tip),0.,1.);
    return length(p-h*tip)-mix(.175,.052,h);
}
void main(){
 if(opacity<0.){
    vec2 p=vec2(abs(offset.x),offset.y+.32);
    float d=min(length(p*vec2(1.,.81))-.31,min(toe(p,vec2(.7,.74)),toe(p,vec2(0.,1.17))));
    float aa=clamp(fwidth(d),.028,.35);
    float edge=smoothstep(-aa,aa,d);
    o=vec4(mix(vec3(.049,.026,.011),vec3(.22,.176,.12),edge),-opacity*(1.-edge));
    return;
 }
 float fade=exp(-dot(offset,offset)*4.5);
 o=vec4(.018,.021,.019,.61*fade*opacity);
}
