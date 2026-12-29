#version 330
uniform vec3 cam,flare;
uniform sampler2D grain;
in vec2 st,dye;
in vec3 N,P;
out vec4 o;
void main(){
    if(P.y<0.||length(cam-P)<.56)discard;
    vec3 v=normalize(cam-P);
    float veins=pow(max(0.,sin(st.x*99.-abs(st.y)*4.)),5.);
    vec3 n=normalize(N+(texture(grain,st*vec2(.53,.068)).rgb-.5)*.22);
    vec3 sun=normalize(vec3(.52,.63,-.67));
    vec3 green=mix(vec3(.052,.094,.055),vec3(.277,.341,.092),dye.x)*dye.y;
    float light=abs(dot(n,sun));
    vec3 c=green*(.61+.61*light+.097*veins+.36*(1.-smoothstep(.0,.058,abs(st.y))));
    c*=.27+.73*smoothstep(.0,.68,st.x);
    c+=vec3(.76,.86,.82)*(.46*pow(abs(dot(n,normalize(v+sun))),81.)+.078*pow(max(0.,1.-abs(dot(n,v))),4.));
    vec3 fl=flare-P;
    c+=vec3(.37,.082,.024)/(1.+dot(fl,fl)*1.32);
    c=mix(c,vec3(.58,.69,.71),1.-exp(-.009*length(cam-P)));
    o=vec4(c,1.);
}
