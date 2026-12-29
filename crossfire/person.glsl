#version 330
uniform float immersed,faction;
uniform sampler2D noiseTex;
uniform sampler2DShadow sunlight;
uniform vec3 eyePt, flare;
uniform mat4 shadowVP;
uniform vec4 travel;
uniform float tm,fatigue;
in vec3 P,N,albedo,local;
in float occ;
flat in int material;
out vec4 o;
vec3 grain(vec3 u){
 return .45*texture(noiseTex,(u.xy+u.z*.39)/512.).rgb+.55*texture(noiseTex,(u.zy+u.x*.61)/512.).bgr;
}
void main(){
 if(immersed<.5 && P.y<.014*sin(13.*P.z+tm*3.7))discard;
 if(material==12){o=vec4(1.9,.7,.14,1.);return;}
 vec3 v=normalize(eyePt-P);
 vec3 n=normalize(N+vec3(.00001));
 if(dot(n,v)<0.)n=-n;
 bool cloth=material==0||material==10||material==11;
 bool metal=material==2||material==6||material==9;
 bool hair=material==8,skin=material==7;
 vec3 grain1=grain(local*116.);
 vec3 grain2=grain(local*636.);
 vec3 grain3=grain(local*36.);
 float patch=dot(vec3(.52,.26,.22),vec3(grain3.x,grain1.x,grain2.x));
 vec3 fleck=grain2-.5;
 float spec=material==9?.111:metal?.71:(skin?.127:(hair?.275:.228));
 float grime=(cloth||material==1)?1.:(skin?.17:.43);
 float dent=grime*(1.-smoothstep(.22,.449,patch));
 float rain=travel.x*smoothstep(.73,.91,grain1.b*.32+.68*grain2.r);
 vec3 base=albedo*(1.+grime*(.44*(grain3.r-.5)+.40*(grain1.g-.5)+.63*fleck.g));
 base=mix(base,vec3(.114,.082,.042),dent*.74);
 float soaked=travel.x;
 vec2 weave=vec2(local.x+local.z*.65,local.y+.7*local.z);
 float thread=.5+.5*cos(weave.x*1640.)*sin(weave.y*1820.);
 float woven=1.-smoothstep(.001,.003,length(fwidth(weave)));
 float mask=smoothstep(.03,.28,.16+local.y)* (1.-smoothstep(.07,.64,local.y+.19*grain3.g));
 if(cloth || material==1 || material==4){
    // Broad undulations stay legible once the individual threads are subpixel.
    float crinkle=sin(weave.y*84.+weave.x*19.+grain3.y*4.);
    float cuff=smoothstep(.158,.25,abs(local.x))*smoothstep(.81,1.1,local.y);
    base*=1.+.16*(thread-.49)*woven+.07*crinkle*(.28+.72*cuff);
    base*=1.-soaked*(.26+.115*grain3.x);
    float stain=smoothstep(.54,.82,.6*grain3.y+.4*grain1.b+.26*mask);
    base=mix(base,vec3(.194,.124,.072)*(.59+.74*grain1.r),(.39+.58*travel.w)*mask*stain);
    float nick=abs(local.y-1.287+local.z*.74+.0025*grain1.y);
    float rip=(1.-smoothstep(.002,.008,nick))*smoothstep(.162,.21,abs(local.x));
    base=mix(base,vec3(.105,.053,.033),smoothstep(.02,.32,travel.y)*rip);
    float fray=smoothstep(.66,.89,grain3.y*.74+grain2.r*.26)*travel.y;
    base=mix(base,vec3(.212,.084,.039),fray);
    spec+=soaked*.18;
    spec*=.74+.48*grain3.b;
 }
 if(skin){
    float freckle=smoothstep(.74,.82,grain2.r)*smoothstep(1.55,1.59,local.y);
    base=mix(base,base*vec3(.69,.49,.38),freckle*.42);
    float flush=exp(-pow(abs((local.y-1.596)/.025),2.))*smoothstep(.02,.043,abs(local.x));
    base*=vec3(1.+.13*flush,.965-.071*flush,.977-.034*flush);
    float hollow=length((vec2(abs(local.x),local.y)-vec2(.029,1.617))/vec2(.022,.009));
    base*=1.-.19*exp(-hollow*hollow);
    base=mix(base,base*vec3(.74,.65,.56),travel.y*smoothstep(.62,.86,grain3.b)*.68);
    base=mix(base,base*vec3(.76,.62,.53),smoothstep(.6,.74,grain1.r+.14*grain3.b)*.23);
    spec+=.075*soaked+.05*fatigue;
 }
 if(hair){
   float strand=sin(local.x*1890.+38.*local.y+27.*sin(28.*local.z));
   base*=.97+.24*strand*woven+.21*(grain3.g-.5);spec=.26+soaked*.22;
 }
 if(cloth){
    float edge=abs(abs(local.x)-.145+.023*cos(12.*local.y));
    float stitch=(1.-smoothstep(.0006,.00165,edge))*smoothstep(.26,.41,fract(local.y*103.))*woven;
    base=mix(base,vec3(.827,.59,.28),stitch*.63);
    base*=.942+.047*grain2.x;
 }
 float nv=abs(dot(n,v));
 vec3 s=normalize(vec3(.49,.56,-.86)),k=normalize(vec3(-.31,.75,.46));
 n=normalize(n+(grain1-.5)*(skin?.038:.12)+fleck*(cloth?.187:(hair?.13:.098))*(.4+.6*woven));
 vec3 p=(shadowVP*vec4(P+n*.0035,1.)).xyz*.5+.5;
 float sh=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)
 sh+=texture(sunlight,vec3(p.xy+vec2(i,j)/1580.,p.z-.00033))*(1./9.);
 if(any(greaterThan(abs(p-.5),vec3(.499))))sh=1.;
 float sun=max(0.,dot(n,s))*sh;
 float sky=.5+.5*n.y;
 float rim=pow(max(.0,1.-nv),3.);
 float fil=pow(max(0.,dot(n,normalize(v+k))),hair?42.:64.);
 float hl=pow(max(dot(n,normalize(s+v)),0.),metal?106.:58.);
 float a=clamp(.08+.97*occ,.26,1.);
 vec3 c=base*(mix(vec3(.44,.42,.42),vec3(.93,1.,1.085),sky)+vec3(.23,.26,.314)*max(0.,dot(n,k)))*a;
 c+=vec3(1.,.857,.653)*(base*sun*(skin?.55:.778)+(hl*spec*1.56+.231*rim*sun)*sh);
 c+=vec3(.63,.78,1.)*(spec*fil*(.52+rain)+rim*(.13+.077*rain))*a;
 c+=vec3(.98,.88,.74)*rain*(sun+.28*sky)*.33*grime;
 if(cloth){
    // Light caught by raised fibres around the shoulder, pack and sleeves.
    float nap=rim*(.32+.68*sky)*a*(1.-.66*soaked);
    c+=(.15*base+vec3(.072,.077,.085))*nap;
 }
 if(skin){
    // Soft wrap from lit cheeks into the jaw, with cool fill from overhead.
    float wrap=smoothstep(-.62,.23,dot(n,s))*(1.-sun);
    c+=vec3(.066,.04,.029)*occ+base*vec3(.22,.124,.087)*wrap*sh;
    c+=vec3(.041,.049,.053)*a*sky*(1.-sun);
    float grazing=pow(clamp(.5+.5*dot(-n,s),0.,1.),3.);
    c+=vec3(.133,.052,.034)*grazing*a*sky;
 }
 if(material==9){
    c=mix(c,base*.85,.51);
    float glimmer=length((vec2(abs(local.x),local.y)-vec2(.0295,1.6218))/vec2(.0011,.0008));
    c+=vec3(.97,.93,.79)*(1.-smoothstep(.54,1.46,glimmer));
    c+=.82*pow(max(0.,dot(reflect(-v,n),k)),40.);
 }
 if(skin)c+=vec3(.088,.039,.022)*rim*(.47+.53*sun);
 if(hair){
    // Broad highlight across the locks, broken up by clumps of wet hair.
    float band=1.-abs(dot(n,normalize(s+v))-.79);
    c+=vec3(.129,.098,.072)*pow(max(0.,band),11.)*(.38+grain3.r)*sh;
    c+=vec3(.136,.098,.06)*pow(max(0.,1.-abs(dot(n,v))),2.)*sky;
 }
 vec3 d=flare-P;
 float ff=1./(1.+dot(d,d)*4.14);
 vec3 l=normalize(d);
 float glow=.87+.085*sin(tm*45.)+.06*cos(tm*27.);
 c+=(base+vec3(.138,.118,.096))*vec3(1.,.23,.063)*glow*ff*(.15+1.8*max(.0,dot(l,n)))*a;
 c+=vec3(1.,.26,.07)*pow(max(0.,dot(n,normalize(l+v))),39.)*ff*spec;
 if(cloth && faction>.5){
    vec3 hue=faction<1.5?vec3(.39,.54,.42):faction<2.5?vec3(.89,.98,1.):faction<3.5?vec3(.12,.61,.73):faction<4.5?vec3(.57,.19,.095):faction<5.5?vec3(.36,.34,.15):vec3(.51,.17,.33);
    c=mix(c,hue*(.14+dot(c,vec3(.4,.62,.28))+.09*grain1.r),.87);
 }
 c-=.49*max(vec3(0.),c-.815);
 c*=.71+.29*smoothstep(.0,.32,P.y);
 c=mix(c,vec3(.60,.67,.702),1.-exp(-.008*length(P-eyePt)));
 o=vec4(c,1.);
}
