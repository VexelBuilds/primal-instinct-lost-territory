#version 330
uniform sampler2DArray atlas;
uniform sampler2D grain;
uniform vec3 cam,flare;
in vec3 P,N,Tan,leafColor;
in vec2 uv;
flat in float species;
in float ao;
out vec4 o;
uniform vec3 focusHero,focusCam;

void main(){
    if(P.y<-.01)discard;
    vec3 delta=cam-P;
    float d=length(delta);
    if(d<8. && focusHero.y>=0.){
        // Keep foreground foliage outside the player silhouette while letting
        // the concealment clump continue to break up the legs.
        vec3 sight=focusHero-focusCam;
        float q=dot(-delta,sight)/dot(sight,sight);
        float fromAxis=length(-delta-sight*clamp(q,0.,1.));
        float radius=mix(.56,.69,clamp(q,0.,1.));
        float keep=smoothstep(radius,radius+.29,fromAxis);
        float fade=(1.-keep)*(1.-smoothstep(.97,1.04,q));
        fade=max(fade,1.-smoothstep(.79,1.27,d));
        float stipple=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if(fade>stipple)discard;
    }
    bool foliage=species>1.5;
    vec2 st=foliage ? clamp(uv,.002,.998) : uv;
    vec4 tex=texture(atlas,vec3(st,species),-.45);
    if(tex.a < .47-.224*smoothstep(7.,51.,d))discard;
    vec3 sun=normalize(vec3(.48,.55,-.86));
    vec3 n=normalize(N);
    vec3 n1=normalize(Tan);
    vec3 n2=cross(n,n1);
    vec3 view=delta/d;
    n=normalize(n+(n1*(tex.g-.5)+n2*(tex.b-.5))*(foliage?.66:1.55));
    if(dot(n,view)<0.)n=-n;
    vec3 base=leafColor*(tex.r*1.93);
    vec2 lightSpace=P.xz-P.y*sun.xz/sun.y;
    float canopy=texture(grain,lightSpace*.00158).x;
    float flecks=texture(grain,lightSpace*.0082).z;
    float light=mix(.33,1.,smoothstep(.31,.64,.68*canopy+.32*flecks+.23*smoothstep(5.,13.,P.y)));
    if(!foliage){
        vec2 bark=P.xz+P.y*vec2(.61,.89);
        float moss=texture(grain,bark*.013).z*.62+texture(grain,bark*.061).y*.38;
        base=mix(base,base*vec3(.722,1.008,.629),smoothstep(.545,.77,moss));
        float ridges=texture(atlas,vec3(uv*vec2(2.85,1.88),species)).r;
        base*=.45+.53*texture(grain,bark*.58).r+.59*ridges;
    }
    float lit=dot(n,sun);
    float through=max(0.,dot(-sun,view));
    float backlight=pow(through,6.);
    float rim=1.-max(0.,dot(n,view));
    float wet=max(0.,dot(normalize(sun+view),n));
    // The underside sees warm ground bounce. The exposed waxy side catches
    // cooler skylight. Use the existing canopy sample for local variation.
    float openness=.55*light+.45*clamp(.5+.5*n.y,0.,1.);
    vec3 diffuse=mix(vec3(.49,.463,.384),vec3(.748,.864,.974),openness);
    diffuse+=vec3(1.,.91,.73)*light*max(0.,lit)*1.016;
    if(foliage){
        float wax=smoothstep(.32,.83,tex.r*.61+flecks*.39);
        base*=mix(vec3(.84,.91,.94),vec3(1.11,1.023,.82),wax);
        float transmit=max(-lit,0.)*(.48+1.08*backlight)*light;
        diffuse+=vec3(1.32,1.133,.62)*transmit;
        diffuse+=vec3(.31,.264,.091)*transmit*wax;
    }
    if(d<29.){
        // Fine branching veins anchored in the blade, silver edges in transmitted sun.
        float stem=abs(uv.x-.5);
        float rib=abs(fract((uv.y-.39*stem-.22*stem*stem)*14.)-.5);
        float aa=clamp(1.-d*.048,0.,1.);
        if(foliage){
            float vein=(1.-smoothstep(.002,.012,stem))+.58*(1.-smoothstep(.02,.142,rib));
            base*=.94+.33*aa*vein;
            base=mix(base,base*vec3(1.51,1.13,.64),smoothstep(.64,.79,tex.b)*.73);
            diffuse+=vec3(.53,.77,.26)*backlight*light*.54;
        }else{
            float lichens=texture(grain,(P.xz+P.y*vec2(.71,.29))*.084).r;
            base=mix(base,vec3(.118,.194,.057)*(.58+tex.r),.83*smoothstep(.42,.70,lichens+.14*n.y-.033*P.y));
        }
    }
    vec3 c=base*diffuse;
    c+=light*vec3(.92,.98,.93)*(.42*pow(wet,62.)+.103*pow(wet,13.));
    // Cool wet reflections from the overhead breaks in the canopy.
    float sky=pow(max(0.,reflect(-view,n).y),9.);
    c+=vec3(.128,.162,.184)*sky*(.61+light*.39)*(foliage?1.:.22);
    c+=vec3(.62,.73,.78)*pow(rim,3.)*(.089+.23*light*backlight);
    c*=ao*(.86+.14*openness);
    vec3 fire=flare-P;
    float hot=dot(n,normalize(fire));
    c+=vec3(.91,.187,.038)*(.11+.89*(foliage?abs(hot):max(0.,hot)))/(1.+1.55*dot(fire,fire));
    float fog=1.-exp(-.0061*d-.000043*d*d);
    vec3 mist=vec3(.49,.57,.61)+vec3(.29,.2,.115)*pow(through,9.);
    o=vec4(mix(c,mist,fog),1.);
}
