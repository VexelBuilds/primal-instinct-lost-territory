#version 330
uniform sampler2D noiseTex,decals;
uniform vec3 cam,flare;
uniform float tm;
in vec3 P,N,uvw,edge;
flat in vec3 tag;
flat in float live;
flat in vec3 hub;
out vec4 o;
float noise1(vec2 u){return texture(noiseTex,u/512.).r;}
const vec3 albedo[14]=vec3[](
    vec3(.204,.223,.241),vec3(.073,.078,.085),vec3(.93,.575,.089),vec3(.274,.215,.167),
    vec3(.946,.623,.122),vec3(.569,.596,.585),vec3(.275,.268,.251),vec3(.95,.62,.14),
    vec3(.617,.114,.061),vec3(.892,.73,.42),vec3(.489,.457,.391),vec3(1.,.816,.621),
    vec3(.323,.306,.288),vec3(.07,.069,.065));
#include sight
void main(){
    clearSight(P);
    if(P.y<.012*sin(P.z*12.+tm*2.3)+.009*cos(P.x*8.1+tm*1.91))discard;
    int id=int(tag.x+.1);
    int g=int(tag.y+.1);
    if(g==5 && P.y>10.14)discard;
    bool cabinet=g==1||g==2;
    if(cabinet){
        float separation=distance(cam.xz,hub.xz);
        float visible=smoothstep(.79,1.49,separation);
        float dither=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if(visible<dither)discard;
    }
    vec3 n=normalize(N),v=normalize(cam-P);
    if(dot(n,v)<0.)n=-n;
    vec3 face=abs(n);
    vec2 uv=face.y>.7?P.xz:face.x>face.z?P.zy:P.xy;
    vec3 base=albedo[id];
    float mesh=1.;
    if(id==6){
        vec2 q=(uv.x+vec2(1,-1)*uv.y)*13.;
        vec2 wire=abs(fract(q)-.5);
        float w=min(wire.x,wire.y);
        if(w>.067)discard;
        mesh=.64+.51*w/.067;
    }
    if(id==4){
        float f=fract(4.56*(uv.x-uv.y));
        if(f<.48)base=albedo[1];
    }
    if(id==9){
        vec2 coord=vec2(.5+(N.z>=0.?uvw.x:-uvw.x),(.5-uvw.y+float(g-1))/3.);
        float mark=texture(decals,coord).r;
        base=mix(vec3(.908,.722,.324),vec3(.058,.053,.039),mark);
    }
    if(id==12){
        vec2 q=fract(uv*vec2(16.,27.))-.5;
        float tread=1.-smoothstep(.12,.18,abs(q.x)+.42*abs(q.y));
        base+=tread*.158;
    }
    float micro=noise1(uv*627.);
    vec3 grain=texture(noiseTex,uv*.241).xyz;
    float patch=.58*noise1(uv*4.6)+.31*noise1(uv*19.2)+.11*grain.r;
    float drip=noise1(uv*vec2(43.,1.72)+patch);
    float seam=min(max(edge.x,edge.y),min(max(edge.y,edge.z),max(edge.z,edge.x)));
    float wear=1.-smoothstep(.0006,.009,seam);
    float stain=smoothstep(.511,.82,.62*patch+.29*drip+.09*micro+wear*.154);
    float corrode=(id==10||id==13)?.04:(id==9?.25:.83);
    base=mix(base,vec3(.34,.173,.094)*(.6+.69*micro),corrode*stain);
    base*=mesh*tag.z*(.836+.226*grain.y+.137*(micro-.5)+.51*(patch-.5));
    if(id!=13&&id!=10)base+=vec3(.136,.134,.119)*wear*smoothstep(.3,.88,patch*.58+.42*grain.x);
    vec3 sun=normalize(vec3(.49,.56,-.86));
    vec3 N1=normalize(n+(grain-.5)*.16);
    float sky=.428+.44*max(0.,N1.y);
    float facing=max(0.,dot(sun,N1));
    float hv=max(0.,dot(N1,normalize(v+sun)));
    float fres=pow(1.-max(0.,dot(N1,v)),3.);
    float ao=.46+.54*smoothstep(.015,.55,P.y);
    if(cabinet){
        // Shadow under the projecting rim and shaded plumbing.
        float distToBox=length(P.xz-hub.xz);
        ao*=1.-.46*(1.-smoothstep(.27,.51,distToBox))*(1.-smoothstep(.68,.76,P.y));
        ao*=1.-.47*exp(-8.*max(0.,1.85-P.y))*(1.-smoothstep(1.84,1.89,P.y));
    }
    if(g==3){
        // Soft contact occlusion between the shaft, moving platform, walls and ceiling.
        float inset=max(abs(P.x+11.38),abs(P.z+15.20));
        ao*=1.-.37*smoothstep(.66,1.36,inset)*smoothstep(.55,.89,face.y);
        ao*=1.-.35*exp(-12.*abs(P.y-.338-(1.-live)*6.72));
    }
    float shield=cabinet?1.-.31*smoothstep(1.53,1.88,P.y)*(1.-smoothstep(1.85,1.92,P.y)):1.;
    vec3 lighting=vec3(.91,.97,1.05)*sky+vec3(.81,.701,.568)*facing;
    lighting+=vec3(.114,.124,.127)*max(0.,dot(n,vec3(-.4,.33,.814)));
    vec3 color=base*lighting*shield;
    color+=vec3(1.,.91,.75)*(.058*wear+.61*pow(hv,51.)+.123*pow(hv,12.));
    color+=vec3(.66,.8,.94)*.159*fres*sky;
    color*=ao;
    vec3 delta=flare-P;
    color+=vec3(.83,.17,.04)*(.08+.92*max(0.,dot(N1,normalize(delta))))/(1.+dot(delta,delta)*2.41);
    float on=smoothstep(.981,1.,live);
    vec3 lamp=mix(vec3(1.,.318,.031)*(.81+.18*sin(tm*5.27+tag.y)),vec3(.084,1.,.334),on);
    if(id==7)color=lamp*1.65+.116+.083*grain;
    if(id==11)color=vec3(1.58,1.32,.85);
    if(cabinet){
        vec3 p=P-hub;
        float ambient=.38*exp(-4.47*length(p-vec3(0.,.82,0.)));
        color+=lamp*ambient;
    }
    if(g==3){
        float y=P.y-(1.-live)*6.72;
        color+=vec3(.202,.174,.112)*exp(-.63*length(vec3(P.x+11.38,y-2.72,P.z+15.20)));
    }
    color=mix(color,vec3(.605,.695,.72),1.-exp(-.0122*length(cam-P)));
    o=vec4(color,1.);
}
