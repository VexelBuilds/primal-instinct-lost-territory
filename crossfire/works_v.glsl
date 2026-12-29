#version 330
uniform mat4 vp;
uniform vec4 dent;
uniform vec3 pressure;
in vec3 p,n,at,ex,ey,ez,data;
out vec3 P,N,coord,local;
flat out vec3 code,dims;
void main() {
    mat3 basis=mat3(ex,ey,ez);
    dims=vec3(length(ex),length(ey),length(ez));
    code=data;
    coord=p;
    local=n;
    P=basis*p+at;
    N=normalize(basis*(n/dims));
    // Crumple the struck post while the rest of the platform oscillates.
    if(dent.w>0. && P.z>12. && P.y<5.8){
        vec3 delta=P-dent.xyz;
        float scale=dent.w*exp(-.47*dot(delta.xz,delta.xz)-1.22*abs(delta.y));
        P.xz+=pressure.xy*(.74*scale);
        N=normalize(N+vec3(0.,sign(delta.y)*.78*scale*dot(N.xz,pressure.xy),0.));
    }
    gl_Position=vp*vec4(P,1.);
}
