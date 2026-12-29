#version 330
uniform mat4 vp,joints[7];
uniform float crumple,damage;
in vec3 point0,normal0,dyes;
in vec2 uv,parts;
out vec3 P,N,tint,object;
out vec2 st;
flat out int kind;
void main(){
    mat4 a=joints[int(parts.y+.5)];
    vec3 folded=point0;
    float crush=crumple*smoothstep(.4,1.45,point0.y);
    folded.y*=1.-.61*crush;
    folded.x+=crush*(.11*sin(8.*point0.z)-.19);
    // Paint and skin panels share the front-corner deformation with their glass.
    float dent=smoothstep(.24,.83,damage)*smoothstep(.68,1.79,-point0.z)*smoothstep(.28,.86,point0.y);
    if(parts.y<.5){
        folded.y+=dent*.092*sin(point0.x*7.9);
        folded.z+=dent*(.117+.095*cos(point0.x*9.3));
    }
    folded.z+=crush*.077*sin(11.*point0.y);
    P=(a*vec4(folded,1.)).xyz;
    N=mat3(a)*normal0;
    gl_Position=vp*vec4(P,1.);
    object=point0;
    tint=dyes;
    st=uv;
    kind=int(parts.x+.5);
}
