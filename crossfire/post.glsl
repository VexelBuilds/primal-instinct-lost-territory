#version 330
uniform sampler2D color,noiseTex,overlay;
uniform float tm, rainPower, flash, venom;
uniform sampler2D depthTex;
uniform mat4 iv;
uniform vec4 clockFX,beam,houseLight;
uniform vec3 beamaim;
uniform float f;
uniform vec3 cam;
float depth(vec2 uv){return .03/(1.0001-texture(depthTex,uv).x);}
float dark(float z,float r){return smoothstep(.0015,.006,z)*(1.-smoothstep(.019,r,z));}
float haze(vec2 p){
    return dot(textureLod(noiseTex,p/512.,0.).rg,vec2(.64,.36));
}
uniform float kick,red,shade,show;
in vec2 tc;out vec4 o;
uniform vec4 cinema,pointLamp;
uniform vec2 driftFX;
uniform mat4 shadowRex,shadowPlayer;
uniform sampler2DShadow rexDepth,playerDepth;
float contact(vec3 pos,mat4 lightSpace,sampler2DShadow d,float spread){
    vec3 u=(lightSpace*vec4(pos,1.)).xyz*.5+.5;
    float edge=max(abs(u.x-.5),abs(u.y-.5));
    if(edge>.498||u.z<0.||u.z>1.36)return 0.;
    float sum=0.;
    for(int i=0;i<5;i++){
        float a=float(i)*2.4;
        sum+=texture(d,vec3(u.xy+spread*sqrt(float(i))*vec2(cos(a),sin(a)),min(u.z-.0035,.99996)));
    }
    return (1.-.2*sum)*(1.-smoothstep(.46,.498,edge));
}
vec3 projectUV(vec3 world){
    vec3 p=transpose(mat3(iv))*(world-cam);
    return vec3(p.xy*f*vec2(1.,1.777778)/max(.001,-p.z)+.5,-p.z);
}
float occlusion(vec3 pos,vec3 toward,float stride){
    float hit=0.;
    for(int j=1;j<=6;j++){
        vec3 p=projectUV(pos+toward*(stride*float(j*j)));
        if(p.z<.1||max(abs(p.x-.5),abs(p.y-.5))>.496)break;
        float diff=p.z-depth(p.xy);
        hit=max(hit,smoothstep(.022,.079,diff)*(1.-smoothstep(.15,.5,diff)));
    }
    return hit;
}
float luma(vec3 c){return dot(c,vec3(.25,.66,.09));}
vec3 edgeFilter(vec2 px,vec3 c){
    float l=luma(texture(color,tc-vec2(px.x,0.)).rgb);
    float r=luma(texture(color,tc+vec2(px.x,0.)).rgb);
    float b=luma(texture(color,tc-vec2(0.,px.y)).rgb);
    float t=luma(texture(color,tc+vec2(0.,px.y)).rgb);
    float hi=max(max(l,r),max(t,b)),lo=min(min(l,r),min(t,b));
    if(hi-lo<max(.052,.14*hi))return c;
    vec2 tangent=normalize(vec2(t-b,l-r)+vec2(.00001))*px;
    vec3 mean=.5*(texture(color,tc-tangent*.78).rgb+texture(color,tc+tangent*.78).rgb);
    return mix(c,mean,.64);
}
float rainWave(vec2 pos){
    vec2 cell=floor(pos);
    float phase=fract(1.59*tm+haze(cell*5.33)*37.);
    float d=length(fract(pos)-.5)-.46*phase;
    return exp(-630.*d*d)*(1.-phase);
}
vec3 puddle(vec3 pos,vec3 ray,vec3 base){
    float ripples=rainPower*(rainWave(pos.xz*1.63)+rainWave(pos.xz*2.17+.5));
    float wave=(haze(pos.xz*11.+.37*tm)-.5)*.06+.1*ripples;
    vec3 bounce=reflect(ray,normalize(vec3(wave,1.,wave*.76)));
    vec3 result=vec3(.52,.635,.696);
    float range=.45;
    for(int j=0;j<9;j++){
        vec3 p=projectUV(pos+bounce*range);
        if(p.z<.1||max(abs(p.x-.5),abs(p.y-.5))>.49)break;
        float dz=p.z-depth(p.xy);
        if(dz>0.&&dz<range*.36){
            result=texture(color,p.xy).rgb;
            break;
        }
        range*=1.54;
    }
    return mix(base,result,.19+.39*pow(1.-abs(ray.y),4.))+vec3(.35)*ripples;
}

#include submerged
void main(){
 vec2 pix=(vec2(tc.x,1.-tc.y))*vec2(1920,1080);
 vec2 dt=tc-.5;
 vec2 px=1./vec2(textureSize(color,0));
 vec3 c=texture(color,tc).rgb;
 float z=depth(tc);
 vec3 ray=(iv*vec4(dt*vec2(1.,.5625)/f,-1.,0.)).xyz;
 vec3 dir=normalize(ray);
 vec3 pos=cam+ray*z;
 vec3 surface=cross(dFdx(pos),dFdy(pos));
 vec3 N=surface/max(.00001,length(surface));
 if(cinema.x>.5)c=edgeFilter(px,c);
 if(cinema.y+cinema.z>.005){
    float centre=clamp(depth(vec2(.5)),2.1,84.);
    float defocus=cinema.z*smoothstep(.07,.55,abs(centre-z)/max(centre,z))*smoothstep(.03,.39,length(dt));
    vec2 travel=clamp(driftFX*vec2(.24,-.41),vec2(-.03),vec2(.03))+dt*.027;
    vec3 acc=c;
    for(int i=1;i<=8;i++){
        float a=2.4*float(i);
        vec2 q=tc+px*defocus*sqrt(float(i))*vec2(sin(a),cos(a))*1.45;
        q+=travel*cinema.y*(float(i)/8.-.56);
        acc+=texture(color,q).rgb;
    }
    c=mix(c,acc/9.,clamp(1.5*defocus+cinema.y,0.,.82));
 }
 // Opposite samples cancel across continuous sloping surfaces.
 float cavity=0.;
 float rot=fract(dot(gl_FragCoord.xy,vec2(.67,.77)))*1.56;
 for(int i=0;i<5;i++){
    float a=rot+float(i)*1.37;
    vec2 offset=vec2(cos(a),sin(a))*px*(2.+float(i)*2.24);
    float h=(z-depth(tc+offset))/z;
    float k=(z-depth(tc-offset))/z;
    cavity+=dark(h,.126)*smoothstep(-.002,.006,h+k)+dark(k,.126)*smoothstep(-.002,.006,h+k);
 }
 // Keep fine contact detail in daylight and preserve colour in deep shade.
 float contactAO=min(.31,.073*cavity)*(1.-.58*smoothstep(16.,60.,z));
 c*=vec3(1.)-contactAO*vec3(1.,.941,.847);
 if(immersed>.5){
    c=flooded(c,dir,pos,N,dt,z);
 }else{
 // Slowly moving bands of sunlit spray, anchored in world space.
 vec3 light=normalize(vec3(.49,.56,-.86));
 if(z<57.){
    float shadeR=contact(pos,shadowRex,rexDepth,.00172);
    float shadeP=cinema.w>.5?contact(pos,shadowPlayer,playerDepth,.0039):0.;
    float occ=0.;
    if(cinema.x>1.5&&dot(N,light)>.0&&z<18.)occ=occlusion(pos,light,.026);
    float mask=max(max(shadeP,shadeR),.71*occ)*(.46-.22*rainPower);
    float facing=max(N.y,.53*dot(N,light));
    c*=vec3(1.)-mask*vec3(1.,.9,.773)*smoothstep(-.11,.61,facing);
 }
 float towards=max(0.,dot(dir,light));
 float mist=0.,shaft=0.;
 float reach=min(length(z*ray),40.);
 vec3 march=dir*reach/9.;
 vec3 p=cam+march*(.4+.24*haze(gl_FragCoord.xy));
 for(int i=0;i<9;i++,p+=march){
    vec2 uv=(p.xz-p.y*light.xz/light.y);
    vec2 wind=vec2(tm*.094,0.);
    float w=haze(.178*uv+wind);
    float v=haze(.521*uv-.4*wind);
    shaft+=smoothstep(.49,.78,w*.71+v*.29)*smoothstep(-1.,6.,p.y+4.);
    mist+=exp(-.54*max(0.,p.y))*(.14+.86*v);
 }
 c=mix(c,vec3(.607,.697,.721),min(.32,(.00153+.00076*rainPower)*reach*mist));
 c+=vec3(1.,.797,.524)*(.0021*reach*shaft*(.23+pow(towards,4.))+.15*pow(towards,10.)*smoothstep(.2,18.,reach))*(1.-.56*rainPower);
 float soft=.42*(1.-smoothstep(.0,.098,tc.y));
 if(soft>0.||kick>.005){
 vec3 mean=vec3(0);
 for(int i=0;i<8;i++){
 float phi=6.28318*float(i)/8.;
 vec2 offs=vec2(cos(phi),sin(phi))*px*2.85*soft+dt*(float(i)-3.)*.009*kick;
 mean+=texture(color,tc+offs).rgb*.125;}
 c=mix(c,mean,min(.72,soft*.59+.58*kick));
 }
 c=(c-.4)*1.081+.389;
 c*=1.-.48*dot(dt,dt);
 c=c*vec3(.985,1.,.995)+vec3(-.004,.009,.018)*(1.-smoothstep(.09,.65,c.r));
 c+=.011*(texture(noiseTex,gl_FragCoord.xy/512.+tm).r-.5);
 c+=max(vec3(0.),c-.82)*.1;

 c*=1.-.43*exp(-tc.x*3.4)*pow(1.-tc.y,10.)-.34*pow(tc.y,9.);
 c=mix(c,vec3(.85,.09,.035),red*smoothstep(.025,.306,dot(dt,dt)));
 // A gust front darkens direct light and throws mist into the beam.
 c*=mix(vec3(1.),vec3(.84,.91,.97),rainPower);
 c=mix(c,vec3(.51,.61,.65),.19*rainPower*smoothstep(5.,56.,z));
 // Wet specular streaks, sunset, moonlight and practical lights.
 
 float wet=clockFX.z*smoothstep(.40,.65,haze(pos.xz*1.51)+.18*(haze(pos.xz*12.)-.5))*smoothstep(.937,.996,N.y)*smoothstep(.91,1.56,cam.y-pos.y);
 c+=wet*.11*vec3(.73,.89,1.)*(1.-smoothstep(13.,59.,z));
 if(cinema.x>1.5&&wet>.02&&z<37.)c=mix(c,puddle(pos,dir,c),wet*.78*(1.-smoothstep(17.,37.,z)));
 vec3 daylight=c;
 float night=clockFX.x;
 float sunset=clockFX.y;
 vec3 dusk=c*vec3(1.18,.79,.61)+vec3(.27,.119,.041)*pow(towards,4.)+vec3(.13,.055,.042)*smoothstep(12.,68.,z);
 c=mix(c,dusk,sunset);
 vec3 cool=c*vec3(.178,.30,.46)+vec3(.008,.022,.061);
 cool*=1.-.28*smoothstep(20.,70.,z);
 float moon=max(0.,dot(dir,normalize(vec3(-.51,.39,-.77))));
 cool+=vec3(.66,.79,.93)*smoothstep(102.,176.,z)*(smoothstep(.9995,.99962,moon)+.22*pow(moon,83.))*(1.-rainPower);
 cool+=max(c-vec3(.89),vec3(0.))*.66;
 cool+=c*max(0.,c.r-1.23*c.g)*.65;
 c=mix(c,cool,night);
 if(beam.w>0.){
    vec3 delta=pos-beam.xyz;
    float len=length(delta);
    float cone=smoothstep(.825,.954,dot(delta/max(len,.01),beamaim));
    float spot=cone*(1.-smoothstep(.0,beam.w,len));
    if(cinema.x>1.5&&spot>.015)spot*=1.-.79*occlusion(pos,-delta/max(len,.01),min(.072,len/36.));
    c+=spot*(daylight+.073)*vec3(1.23,1.13,.91)*(.47+.72*night);
 }
 if(houseLight.w>0.){
   c*=(1.-.026*smoothstep(.66,.91,sin(tm*13.)*cos(tm*19.)));
   c+=vec3(1.12,.88,.59)*(daylight+.095)*(1.-smoothstep(.0,houseLight.w,length(pos-houseLight.xyz)))*(.41+.89*night);
 }
 if(pointLamp.w>.5){
   vec3 delta=pointLamp.xyz-pos;
   float illumination=1./(1.+dot(delta,delta)*.46);
   vec3 temp=pointLamp.w>1.5?vec3(1.48,.71,.24):vec3(1.05,.13,.037);
   c+=temp*illumination*(.19+daylight)*(.44+.66*max(0.,dot(N,normalize(delta))));
 }
 // Cool canopy fill, warm highlights, gentle roll-off for fire and bright sky.
 vec3 bright=vec3(0.);
 if(cinema.x>1.5){
    for(int i=0;i<8;i++){
        float a=2.4*float(i);
        vec3 tap=texture(color,tc+px*vec2(sin(a),cos(a))*float(i+2)).rgb;
        bright+=min(max(tap-.91,0.),vec3(2.))*.032;
    }
 }
 c+=bright;
 float y=luma(c);
 vec3 tint=mix(vec3(.948,1.024,1.047),vec3(1.069,1.017,.953),smoothstep(.155,.67,y));
 c=(c*1.012-y*.012)*mix(tint,vec3(1.),night*.61);
 c=c+(.071-.039*night)*(2.*smoothstep(.04,.83,c)-c);
 c+=vec3(.013,.015,.015)*(1.-smoothstep(.0,.21,y))*(1.-night);
 c=max(c,vec3(.009));
 vec3 peak=max(c-.78,vec3(0.));
 c=min(c,.78)+peak/(1.+peak*4.);
 c=mix(c,vec3(1.,.98,.89),clockFX.w);
 c+=flash*vec3(.31,.37,.49)*(.36+.64*max(dir.y+.15,0.)+max(0.,.51-dot(c,vec3(.22,.63,.15))));
 }
 if(venom>.001){
   vec2 cell=dt*vec2(6.,3.375)+vec2(.14,tm*.137);
   float spread=haze(floor(cell)*7.1);
   float edge=length((fract(cell)-.5)*vec2(1.,.82));
   float stain=(1.-smoothstep(.09,.48,edge))*smoothstep(.27,.63,spread);
   float burn=venom*min(.95,stain+.14+dot(dt,dt)*1.81);
   vec3 doubles=texture(color,tc+vec2(.023,.012)*venom).rgb;
   c=mix(c,doubles*vec3(.65,.86,.39)+vec3(.063,.084,.024),burn);
 }
 float veil=1.-smoothstep(-.12,.75,tc.x);
 c=mix(c,vec3(.013,.039,.044),shade*(.095+.86*veil+.42*pow(1.-tc.y,5.)));
 if(show>.5){
  vec4 hud=texture(overlay,vec2(tc.x,1.-tc.y));
  c=mix(c,hud.rgb,hud.a);
 }
 o=vec4(c,1.);
}
