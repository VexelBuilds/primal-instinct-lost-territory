#version 330
in vec2 local;in vec4 col;in float kind;
out vec4 o;
void main(){
 float r=dot(local,local);
 if(r>1.)discard;
 float a=kind<-.5?pow(max(0.,1.-r),3.):1.-smoothstep(.075,1.,r);
 o=vec4(col.rgb,col.a*a);
}
