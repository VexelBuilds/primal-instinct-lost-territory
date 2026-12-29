#version 330
in vec3 v;
in vec4 leaf;
out vec3 P;
out vec3 albedo;
out vec2 edge;
uniform mat4 vp;
uniform float tm;
void main(){
    P=v;
    P.x+=.042*leaf.z*min(1.,leaf.w)*sin(v.x*.8+v.z+tm*1.94);
    edge=leaf.zw;
    albedo=leaf.x<0.?vec3(.105,.092,.071):mix(vec3(.046,.126,.069),vec3(.451,.523,.129),leaf.x)*leaf.y;
    gl_Position=vp*vec4(P,1.);
}
