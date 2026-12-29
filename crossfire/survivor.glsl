#version 330
uniform mat4 vp, bones[24];
in vec3 v,vn,dye;
in float kind,ao;
in vec4 bone,weight;
out vec3 P,N,albedo,local;
uniform float tm,fatigue;
uniform vec4 travel;
out float occ;
flat out int material;
void main(){
 ivec4 j=ivec4(bone);
 mat4 m=weight.x*bones[j.x]+weight.y*bones[j.y]+weight.z*bones[j.z]+weight.w*bones[j.w];
 vec3 fitted=v;
 vec3 normal=vn;
 if(kind==8. && v.z>.115){
    float w=smoothstep(.115,.33,v.z);
    fitted.x+=w*(.012+.026*travel.z)*sin(tm*6.-v.z*11.);
    fitted.y+=w*.011*sin(tm*9.-v.z*18.);
 }
 if(bone.x==5. && v.z>.22){
    float k=smoothstep(.22,.4,v.z)*travel.z;
    fitted.z+=.012*k*sin(13.*tm-v.y*6.);
    fitted.y+=.009*k*sin(13.*tm);
 }
 if(kind==7. && v.y>1.52 && v.y<1.58 && v.z<-.05)
    fitted.y-=.0035*(1.-smoothstep(1.545,1.58,v.y))*(.6+.4*sin(6.*tm))*max(fatigue,travel.y);
 // Round the jaw and brow without moving the animation sockets or eyeballs.
 if(kind==7. && bone.x==4.){
    float edge=smoothstep(.051,.097,-v.z);
    float chin=exp(-pow(abs((v.y-1.519)/.023),2.));
    float brow=exp(-pow(abs((v.y-1.637)/.014),2.));
    fitted.z+=edge*(.007*chin+.0039*brow);
    fitted.x*=1.+.099*chin;
    fitted.y+=.0068*chin*edge;
    fitted.y-=.0015*max(fatigue,travel.y)*brow;
    // Smooth cheek and forehead facets, retaining the nose and eye sockets.
    float cheek=smoothstep(.014,.038,abs(v.x))*(1.-smoothstep(.06,.073,abs(v.x)));
    float temple=smoothstep(1.635,1.665,v.y);
    float face=edge*smoothstep(1.544,1.572,v.y)*max(cheek,temple);
    vec3 contour=(v-vec3(0.,1.616,-.008))*vec3(1.16,.64,.99);
    normal=normalize(mix(vn,normalize(contour+vec3(.00001)),.31*face));
 }
 if(kind==8. && v.z<.078)
    fitted.x+=.0011*sin(v.z*171.+v.x*70.)*cos(v.y*268.);
 if(kind==0.){
    float elbow=smoothstep(.141,.25,abs(v.x))*smoothstep(1.05,1.27,v.y);
    fitted+=vn*elbow*(.0025*sin(138.*v.y+5.*sin(72.*v.z))+.0019*sin(180.*v.y+21.*v.x+tm*travel.z*4.));
 }
 P=(m*vec4(fitted,1.)).xyz;
 N=mat3(m)*normal;
 local=v;
 albedo=dye;
 material=int(kind+.5);
 occ=ao;
 gl_Position=vp*vec4(P,1.);
}
