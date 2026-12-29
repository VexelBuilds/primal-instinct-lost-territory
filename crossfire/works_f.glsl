#version 330
uniform sampler2D noiseTex,decals;
uniform vec3 cam,flare,hero;
uniform float tm;
uniform vec4 dent;
uniform vec3 pressure;
in vec3 P,N,coord,local;
flat in vec3 code,dims;
out vec4 o;
#include sight
const vec3 albedo[21]=vec3[](
    vec3(.183,.215,.236),vec3(.579,.608,.603),vec3(.945,.561,.098),vec3(1.,.754,.105),
    vec3(1.,.723,.17),vec3(.314,.344,.339),vec3(.345,.359,.365),vec3(.486,.444,.384),
    vec3(.077,.083,.086),vec3(.435,.275,.168),vec3(.538,.189,.099),vec3(.176,.313,.348),
    vec3(.322,.409,.279),vec3(.393,.283,.172),vec3(.816,.83,.729),vec3(.995,.738,.184),
    vec3(.985,.752,.133),vec3(1.,.462,.054),vec3(.781,.784,.716),vec3(.054,.061,.068),vec3(1.,.846,.622));
float raw(vec2 uv){return texture(noiseTex,uv/512.).r;}
void main(){
    clearSight(P);
    // When orbiting above the south platform, retract the canopy so the
    // player can watch a charge or aim a throw into the basin below.
    if(focusHero.y>6.3 && focusHero.z>11. && P.z>12. && P.y>8.57){
        float fade=smoothstep(8.19,8.91,cam.y)*smoothstep(6.3,7.08,focusHero.y);
        float grain=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
        if(grain<fade)discard;
    }
    if(P.y<.009*sin(P.x*6.8+tm*3.2)+.006*cos(P.z*8.8-tm*2.4))discard;
    int id=int(code.x+.1);
    vec3 n=normalize(N),v=normalize(cam-P);
    if(dot(n,v)<0.)n=-n;
    vec3 axis=abs(local),edge=(.5-abs(coord))*dims;
    vec3 q=coord*dims;
    vec2 uv=axis.y>.68?q.xz:axis.z>.7?q.xy:q.zy;
    vec3 col=albedo[id];
    float seam=min(max(edge.x,edge.y),min(max(edge.y,edge.z),max(edge.z,edge.x)));
    float wear=1.-smoothstep(.001,.012,seam);
    float distanceEye=length(P-cam);
    vec2 under=uv+vec2(.723,-.171)*code.y*66.+P.xz*.016;
    vec3 grain=texture(noiseTex,under*.357).rgb;
    float patchy=.52*raw(under*3.12)+.36*raw(under*12.7)+.12*grain.g;
    float rain=raw(under*vec2(46.,1.84)+patchy);
    float fog=1.-exp(-.00168*distanceEye-.000105*distanceEye*distanceEye);
    float scratch=smoothstep(.53,.807,.62*patchy+.18*rain+.2*grain.r+.17*wear);
    float occlusion=.64+.36*smoothstep(.0,.4,P.y);
    float weather=.94;
    // Inset service lines and the tower knees sit in the shadow of the deck.
    vec2 a=P.xz+vec2(.5,24.5);
    vec2 b=P.xz-vec2(8.,18.);
    float layer=dot(a,vec2(-.32777,.94475));
    float nearDeck=(1.-smoothstep(1.38,1.97,abs(layer)))*(1.-smoothstep(25.4,26.79,abs(dot(a,vec2(.94475,.32777)))));
    float nearTower=1.-smoothstep(2.26,3.37,length(b*vec2(.735,1.)));
    occlusion*=1.-.32*nearDeck*smoothstep(4.72,7.48,P.y)*(1.-smoothstep(7.52,7.59,P.y));
    occlusion*=1.-.37*nearTower*smoothstep(4.72,6.43,P.y)*(1.-smoothstep(6.47,6.61,P.y));
    occlusion*=1.-.17*nearTower*smoothstep(6.4,6.61,P.y);

    if(id==4) {
        float k=fract((uv.x+uv.y)*3.75);
        col=mix(albedo[19],col,smoothstep(.45,.48,k));
    }
    if(id==5) {
        vec2 r=uv*vec2(12.,24.);
        r.x+=.5*mod(floor(r.y),2.);
        vec2 joint=abs(fract(r)-.5);
        float bump=1.-smoothstep(.19,.252,joint.x*.568+joint.y);
        col+=vec3(.111,.113,.114)*bump*(1.-smoothstep(6.,15.,distanceEye));
        occlusion*=1.-.47*exp(-18.*seam);
    }
    if(id==6) {
        vec2 r=abs(fract(uv*vec2(12.,24.))-.5);
        float ridge=min(1.152*r.x,r.y);
        float fade=smoothstep(5.,14.,distanceEye);
        if(ridge>.108+.415*fade && axis.y>.85)discard;
        col*=.78+(.415*exp(-ridge*23.)-.29*fade);
        occlusion*=1.-.39*exp(-12.*seam);
    }
    if(id==13) {
        float grainy=raw(under*vec2(7.,122.)+patchy);
        float join=abs(fract(uv.y*5.36)-.5);
        col*=.775+.467*grainy;
        col*=1.-.61*smoothstep(.462,.498,join);
        weather=.23;
    }
    if(id==14||id==15){
        float mark=texture(decals,vec2(.5+coord.x*sign(local.z),(.5-coord.y+code.z)/4.)).r;
        col=mix(id==14?albedo[19]:col,id==14?col:albedo[19],mark);
        weather=.57;
    }
    if(id==16){
        float line=abs(abs(coord.x)*.7+coord.y);
        line=min(line,abs(abs(coord.x)*.7+coord.y-.32));
        col=mix(col,albedo[19],(1.-smoothstep(.089,.095,line))*(1.-smoothstep(.415,.418,abs(coord.x))));
    }
    if(id==7||id==8)weather=.08;
    if(id==3||id==16)weather=.49;
    if(id==2)weather=1.09;
    col=mix(col,vec3(.364,.173,.085)*(.68+.544*rain),weather*scratch);
    col*=code.y*(.815+.342*grain.g+.43*(patchy-.5));
    if(id<4||id==5||id==6||id==9||id==13){
        float moss=smoothstep(.536,.83,patchy*.74+rain*.26+.06*n.y);
        col=mix(col,vec3(.19,.24,.111)*(.74+.6*grain.r),moss*(id==2?.42:.27));
    }
    if(id!=7&&id!=8&&id!=13)col+=vec3(.154,.148,.137)*wear*grain.b;
    if(id>=10&&id<=13)occlusion*=.74+.24*smoothstep(-.44,-.2,coord.y);
    // Dry contact under a climber's boots, cast on the catwalk.
    vec3 h=P-hero+vec3(0.,.895,0.);
    if(id==5||id==6||id==2){
        float shade=exp(-dot(h.xz,h.xz)*2.37-abs(h.y)*2.46);
        occlusion*=1.-.619*shade;
    }
    if(id!=7 && id!=8 && id!=13 && id!=17 && distanceEye<41.){
        float pitting=smoothstep(.59,.76,.36*rain+.38*patchy+.26*grain.y+.19*wear);
        float streak=raw(under*vec2(120.,2.9)+grain.g*.5);
        col=mix(col,vec3(.33,.142,.048)*(.53+streak),pitting*.74);
        col+=vec3(.205,.197,.157)*wear*smoothstep(.53,.72,grain.x);
    }
    vec3 dir=normalize(vec3(.48,.55,-.86));
    vec3 nw=normalize(n+(grain-.5)*.119);
    vec3 H=normalize(v+dir);
    float sky=.491+.43*max(0.,nw.y);
    float f=max(0.,dot(nw,dir));
    float spec=max(0.,dot(H,nw));
    float fres=pow(1.-max(0.,dot(v,nw)),3.0);
    float wet=(id==13||id==7)?.238:.96;
    vec3 light=vec3(.865,.966,1.018)*sky+vec3(.84,.721,.571)*f;
    vec3 c=light*col;
    c+=wet*(vec3(.647,.798,.929)*fres*sky*.228+
        vec3(1.,.912,.753)*(.039*wear+.697*pow(spec,57.)+.124*pow(spec,12.)));
    c*=occlusion;
    vec3 delta=flare-P;
    c+=vec3(.947,.217,.064)*(.096+.93*max(0.,dot(nw,normalize(delta))))/(1.+dot(delta,delta)*1.77);
    if(id==3||id==16)c+=col*.226;
    if(id==17)c=vec3(1.413,.462,.024)*(.885+.24*sin(tm*5.27));
    if(dent.w>0. && P.z>12. && P.y<5.8){
        vec3 delta=P-dent.xyz;
        float strain=dent.w*exp(-.72*dot(delta,delta));
        float crack=smoothstep(.47,.77,grain.b*.23+patchy*.57+.4*rain);
        c*=1.-strain*(.36+.46*crack);
        c+=strain*vec3(.31,.24,.15)*smoothstep(.45,.93,grain.r);
        c+=strain*vec3(1.5,.51,.095)*exp(-7.*pressure.z)*(.55+.91*crack);
    }
    o=vec4(mix(c,vec3(.49,.57,.61),fog),1.);
}
