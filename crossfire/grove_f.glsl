#version 330
uniform sampler2DArray atlas;
uniform sampler2D grain;
uniform vec3 cam,flare,focusHero;
uniform float driver;
in vec3 P,N,Tan,leafColor;
in vec2 uv;
flat in float species;
in float ao;
out vec4 o;

void main(){
    if(P.y<-.012)discard;
    vec3 delta=cam-P;
    float d=length(delta);
    if(d<12. && focusHero.y>=0.){
        // Keep foliage outside the rider's silhouette, even on a long orbit.
        vec3 sight=focusHero-cam;
        float q=dot(-delta,sight)/max(.01,dot(sight,sight));
        float fromAxis=length(-delta-sight*clamp(q,0.,1.));
        float radius=mix(.55,.7,clamp(q,0.,1.))+.48*driver;
        float fade=(1.-smoothstep(radius,radius+.31,fromAxis))*(1.-smoothstep(.94,1.04,q));
        fade=max(fade,1.-smoothstep(.84,1.31,d));
        float stipple=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if(fade>stipple)discard;
    }
    bool leaf=species>1.5;
    vec4 tex=texture(atlas,vec3(leaf?clamp(uv,.002,.998):uv,species),-.42);
    if(tex.a < .47-.21*smoothstep(8.,49.,d))discard;
    vec3 sun=normalize(vec3(.48,.55,-.86));
    vec3 view=delta/d;
    float forward=max(0.,dot(-sun,view));
    vec3 mist=vec3(.49,.57,.61)+vec3(.29,.2,.115)*pow(forward,9.);
    float fog=1.-exp(-.0061*d-.000043*d*d);
    vec3 base=leafColor*(1.93*tex.r);
    if(d>67.){
        // Distant, backlit crowns and stems.
        float scatter=leaf?.3*forward:.03;
        vec3 distant=base*ao*(.77+scatter+.47*max(0.,dot(N,sun)));
        o=vec4(mix(distant,mist,fog),1.);
        return;
    }
    vec3 n=normalize(N);
    vec3 tangent=normalize(Tan);
    n=normalize(n+(tangent*(tex.g-.5)+cross(n,tangent)*(tex.b-.5))*(leaf?.67:1.54));
    if(dot(n,view)<0.)n=-n;
    vec2 lightSpace=P.xz-P.y*sun.xz/sun.y;
    float canopy=texture(grain,lightSpace*.00158).x;
    float flecks=texture(grain,lightSpace*.0082).z;
    float light=mix(.32,1.,smoothstep(.31,.64,.68*canopy+.32*flecks+.21*smoothstep(5.,13.,P.y)));
    float lit=dot(n,sun);
    float backlight=pow(forward,6.);
    // The underside sees warm ground bounce. The exposed waxy side catches
    // cooler skylight. Use the existing canopy sample for local variation.
    float openness=.55*light+.45*clamp(.5+.5*n.y,0.,1.);
    vec3 diffuse=mix(vec3(.49,.463,.384),vec3(.748,.864,.974),openness);
    diffuse+=vec3(1.,.91,.73)*light*max(0.,lit)*1.016;
    if(leaf){
        float dry=smoothstep(.42,.86,canopy+.06*flecks);
        base*=mix(vec3(.83,.97,1.06),vec3(1.138,1.02,.89),dry);
        float wax=smoothstep(.32,.83,tex.r*.61+flecks*.39);
        base*=mix(vec3(.84,.91,.94),vec3(1.11,1.023,.82),wax);
        float transmit=max(-lit,0.)*(.48+1.08*backlight)*light;
        diffuse+=vec3(1.32,1.133,.62)*transmit;
        diffuse+=vec3(.31,.264,.091)*transmit*wax;
    }else{
        vec2 bark=P.xz+P.y*vec2(.61,.89);
        float moss=texture(grain,bark*.013).z*.62+texture(grain,bark*.061).y*.38;
        base=mix(base,base*vec3(.704,1.083,.624),smoothstep(.53,.75,moss));
        float ridges=texture(atlas,vec3(uv*vec2(2.85,1.88),species)).r;
        base*=.45+.53*texture(grain,bark*.58).r+.59*ridges;
    }
    if(d<29.){
        // Fine branching veins anchored in the blade, silver edges in transmitted sun.
        float stem=abs(uv.x-.5);
        float rib=abs(fract((uv.y-.39*stem-.22*stem*stem)*14.)-.5);
        float aa=clamp(1.-d*.048,0.,1.);
        if(leaf){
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
    float wet=max(0.,dot(normalize(sun+view),n));
    c+=light*vec3(.92,.98,.93)*(.36*pow(wet,62.)+.095*pow(wet,13.));
    float sky=pow(max(0.,reflect(-view,n).y),9.);
    c+=vec3(.128,.162,.184)*sky*(.61+light*.39)*(leaf?1.:.22);
    float rim=1.-max(0.,dot(n,view));
    c+=vec3(.62,.73,.78)*pow(rim,3.)*(.089+.23*light*backlight);
    c*=ao*(.86+.14*openness);
    vec3 fire=flare-P;
    float hot=dot(n,normalize(fire));
    c+=vec3(.91,.187,.038)*(.11+.89*(leaf?abs(hot):max(0.,hot)))/(1.+1.55*dot(fire,fire));
    o=vec4(mix(c,mist,fog),1.);
}
