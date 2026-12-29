#version 330
in vec3 point0,normal0,dye;
in vec4 seed,style;
uniform vec3 cam,swimmer;
uniform float tm,group;
uniform mat4 vp;
out vec3 P,N,col;
out float blade;
void main(){
    vec3 p=point0;
    vec3 base=seed.xyz;
    float theta=style.x;
    float scale=seed.w;
    col=dye*(.76+.46*style.z);
    blade=0.;
    if(group>1.5){
        float j=style.y;
        float phase=tm*(.37+.19*style.w)+theta;
        float wag=tm*7.2+1.7*j+style.z*13.;
        base+=vec3(cos(phase)*2.25,.21*sin(phase*2.3),sin(phase)*2.25);
        base+=vec3(sin(2.36*j)*.37*j,.21*sin(j*4.+phase)+.18*sin(j),.24*cos(2.36*j)*j);
        theta=-phase;
        float slip=max(0.,.19-p.z);
        p.x+=sin(wag+p.z*7.)*slip*slip*.47;
        vec3 delta=base-swimmer;
        base+=delta/max(.25,length(delta))*max(0.,2.5-length(delta))*.82;
        col*=.75+.22*sin(j*14.)+.14*cos(wag);
    }else if(group>.5){
        blade=max(p.y,0.);
        float sway=sin(tm*1.62+base.x*.68+base.z*.51+p.y*.94);
        base.xz+=vec2(.16+.12*sway,.06*cos(sway+theta))*blade*blade*scale;
    }else{
        p.y*=.63+style.y*.89;
        p.z*=.65+.72*style.z;
    }
    mat2 turn=mat2(cos(theta),-sin(theta),sin(theta),cos(theta));
    p.xz=turn*p.xz;
    N=normal0;
    N.xz=turn*N.xz;
    scale*=1.-smoothstep(19.,28.,length(base-cam));
    P=base+p*scale;
    gl_Position=vp*vec4(P,1.);
}
