#version 330
uniform mat4 vp;
uniform vec3 drive;
in vec3 p,n,center,ex,ey,ez;
in vec4 code;
out vec3 P,N,uvw,edge;
flat out vec3 tag;
flat out float live;
flat out vec3 hub;
void main(){
    mat3 frame=mat3(ex,ey,ez);
    vec3 dim=vec3(length(ex),length(ey),length(ez));
    uvw=p;
    edge=dim*(.5-abs(p));
    N=normalize(frame*(n/dim));
    P=frame*p+center;
    int group=int(code.y+.1);
    tag=code.xyw;
    hub=vec3(group==1?-8.4:8.4,1.286,-5.8);
    live=group==1?drive.x:group==2?drive.y:drive.z;
    if(code.z>.5){
        vec3 pivot=hub+vec3(0.,0.,.385);
        float a=-1.78*live;
        mat2 r=mat2(cos(a),sin(a),-sin(a),cos(a));
        P.yz=pivot.yz+r*(P.yz-pivot.yz);
        N.yz=r*N.yz;
    }
    if(group==3||group==5)P.y+=(1.-drive.z)*6.72;
    gl_Position=vp*vec4(P,1.);
}
