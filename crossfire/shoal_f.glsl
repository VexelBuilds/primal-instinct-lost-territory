#version 330
uniform vec3 cam;
uniform float group;
uniform sampler2D grain;
in vec3 P,N,col;
in float blade;
out vec4 o;
void main(){
    if(P.y>-.04 || distance(cam,P)<.18)discard;
    vec3 n=normalize(N+vec3(.0001)),v=normalize(cam-P);
    if(dot(n,v)<0.) n=-n;
    vec3 l=normalize(vec3(.47,.81,-.43));
    vec2 uv=P.xz+vec2(.32,.83)*P.y;
    vec3 grain3=texture(grain,uv*.17).rgb;
    vec3 c=col;
    if(group<.5){
        n=normalize(n+(grain3-.5)*.35);
        float algae=smoothstep(.16,.63,texture(grain,uv*.006).g+grain3.r*.42+n.y*.11-.36);
        c*=.68+.5*grain3.x;
        c=mix(c,vec3(.204,.24,.107)*(.71+grain3.y*.29),algae*.8);
    }else if(group<1.5){
        c*=.69+.35*abs(dot(n,l))+.16*blade+.08*grain3.r;
    }
    c*=.49+.6*max(0.,dot(n,l));
    float spec=pow(max(0.,dot(normalize(l+v),n)),22.);
    c+=vec3(.85,.93,.94)*spec*(group>1.5?.9:.054);
    o=vec4(c,1.);
}
