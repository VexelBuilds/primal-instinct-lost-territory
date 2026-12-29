#version 330
uniform float immersed;
uniform vec4 conditions;
uniform sampler2D relief;
uniform sampler2D albedo,bumps,ao,noiset;
uniform sampler2DShadow dmap;
uniform mat4 light;
uniform float t;uniform vec3 cam,flare;
in vec3 P,N,A,B,model;
in vec2 st;
out vec4 o;
float shadow(){
 vec3 p=(light*vec4(P+.006*normalize(N),1)).xyz*.5+.5; float s=0.;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)s+=texture(dmap,vec3(p.xy+vec2(i,j)/1680.,p.z-.00068));
 return s/9.;
}
#include sight
void main(){
    clearSight(P);
 if(immersed<.5 && P.y<.015*sin(9.*P.x+t*2.6)+.011*cos(9.*P.z+t*3.2))discard;
 vec3 v=normalize(cam-P);vec3 a=texture(albedo,st).rgb;
 vec3 b=texture(bumps,st).xyz*2.-1.;
 float occ=texture(ao,st).r;
 vec3 nr=texture(noiset,st*2.93).xyz-.5;
 vec3 fleck=texture(noiset,st*.59).rgb-.5;
 // The two spherical eyes occupy one UV island. The tiny slit in the
 // original map blurs into orange at hunting distance. Rebuild its profile
 // at display resolution and shade the curved cornea independently.
 vec2 irisUV=(st-vec2(.39645,.96108))/.0132;
 float globe=1.-smoothstep(1.56,1.65,length(irisUV));
 globe*=1.-smoothstep(.075,.10,length(vec3(abs(model.x),model.yz)-vec3(.280,5.419,4.574)));
 float enamel=smoothstep(.64,.83,a.r)*smoothstep(.53,.86,a.g);
 float red=smoothstep(.12,.32,a.r-a.g);
 float flesh=smoothstep(.06,.15,a.r-a.g)*smoothstep(.02,.075,a.b-a.g+.041);
 float detail=(1.-enamel)*(1.-flesh)*(1.-globe);
 b.xy+=detail*(.55*(texture(bumps,st*3.7).xy*2.-1.)+.17*nr.xy);
 // Contour-aligned scales. Larger shields on the snout, pebbling on the throat.
 
 vec2 reliefUV=vec2(model.z+.21*abs(model.x),model.y+.34*abs(model.x));
 // Break up the straight rows at the cheek and follow the lip line.
 float muzzle=smoothstep(4.12,4.81,model.z);
 reliefUV.y+=muzzle*(.094*(model.z-4.6)+.04*abs(model.x));
 reliefUV+=.013*fleck.xy;
 vec4 cell=texture(relief,reliefUV*.53);
 vec4 pebble=texture(relief,mat2(1.09,.63,-.63,1.09)*reliefUV);
 float plate=smoothstep(3.8,5.1,model.z)*smoothstep(4.6,5.08,model.y);
 vec4 pores=mix(pebble,cell,.43+.48*plate);
 float crease=1.-smoothstep(.09,.53,pores.b);
 float erosion=1.-smoothstep(.006,.026,abs(model.y-5.43+.59*(model.z-4.55)+.014*sin(27.*model.z)));
 erosion*=smoothstep(4.4,4.62,model.z)*(1.-smoothstep(4.89,4.99,model.z))*step(0.,model.x);
 b.xy+=detail*((pores.xy-.5)*1.43+vec2(erosion*.28,0.));
 // Fade subpixel normal noise before it can sparkle on a running animal.
 float resolve=1.-smoothstep(.012,.065,max(fwidth(reliefUV.x),fwidth(reliefUV.y)));
 vec3 n=normalize(mix(N*b.z+(.59+.36*resolve)*(A*b.x+B*b.y),N,globe));
 vec3 sun=normalize(vec3(.49,.56,-.86)), sky=normalize(vec3(-.68,.8,.22));
 vec3 h=normalize(sun+v);float nv=clamp(dot(n,v),0.,1.);
 float sat=dot(a,vec3(.26,.59,.15));
 vec3 base=mix(vec3(sat*sat*1.3),a*a,.28)*vec3(1.09,1.025,.88);
 base=mix(base,pow(a,vec3(1.48))*vec3(1.15,1.27,.85),red);
 base=mix(base,a*vec3(.84,.80,.83),flesh);
 base=mix(base,a*vec3(1.03,1.,.95),enamel);
 base*=1.+detail*(fleck.y*.23+nr.x*.101+.34*(pores.a-.5)-.25*crease);
 base=mix(base,vec3(.27,.149,.109),erosion*detail*.84);
 float mud=(1.-smoothstep(.01,1.15,model.y+.29*fleck.y+.19*cell.a))*(.31+.59*conditions.x);
 base=mix(base,vec3(.20,.136,.071)*(.85+cell.a*.55),mud);
 base*=1.-.163*conditions.x*detail;
 base*=1.-vec3(.20,.27,.38)*enamel*(1.-occ);
 if(flesh>.01)base=mix(base,base*vec3(1.14,.78,.87),.8*flesh);
 float sd=shadow();
 float lit=clamp(dot(n,sun),0.,1.)*sd;
 float fres=pow(1.-nv,3.);
 float above=.5+.5*n.y;
 vec3 color=base*(mix(vec3(.58,.52,.46),vec3(.84,.945,1.06),above)+.22*max(dot(n,sky),0.)+lit*vec3(1.56,1.21,.91));
 // Rain breaks into highlights on raised scales, with a broader damp sheen
 // in the skin folds. The grain follows the mesh even during a quick turn.
 float film=clamp(.39+.33*fleck.g+.32*nr.y+.23*occ+.26*flesh+.21*pores.b,0.,1.);
 float ndh=max(dot(n,h),0.);
 float spec=(.12+.22*conditions.x+.29*flesh)*pow(ndh,31.)+film*(.44+.76*conditions.x+flesh)*(.30*pow(ndh,68.)+1.62*pow(ndh,202.));
 color+=vec3(1,.87,.67)*(spec*sd*(.29+.71*resolve)+.45*fres*lit);
 color+=vec3(.68,.8,1.)*(.17*fres*above+.147*pow(max(dot(n,normalize(sky+v)),0.),52.)+.022*smoothstep(0.,.25,reflect(-v,n).y));
 vec3 toF=flare-P;
 color+=vec3(1.,.21,.064)*(.07+.93*max(dot(n,normalize(toF)),0.))*1.6/(1.+dot(toF,toF)*.59);
 vec3 reflection=reflect(-v,n);
 float sheen=max(dot(reflection,normalize(toF)),0.);
 color+=vec3(1.,.27,.084)*(1.64*film*pow(sheen,34.))/(1.+.27*dot(toF,toF));
 color*=mix(.18,1.,occ*occ)*mix(.6,1.,smoothstep(0.,.6,P.y));
 // A broad skylight reflection reveals the brow even on the shadow side.
 // The tongue and gums retain moisture between storms.
 float tissue=muzzle*max(flesh,.43*enamel);
 float enamelLight=pow(max(dot(reflection,sky),0.),18.);
 float skylight=smoothstep(-.12,.76,reflection.y);
 color+=vec3(.59,.76,.90)*(.019+.099*fres)*skylight*(.39+.61*occ)
        *(.59+conditions.x+.68*tissue)*(.65+.35*pores.b);
 color+=tissue*(.21*enamelLight+.042*skylight)*vec3(1.,.88,.82);
 color+=vec3(.14,.049,.023)*tissue*flesh*(1.-sd)*(.38+.62*occ);
 if(globe>0.){
    float r=length(irisUV);
    float pupil=smoothstep(.25,.32,length(irisUV*vec2(.72,1.34)));
    float angle=atan(irisUV.y,irisUV.x+.00001);
    float veins=.5+.18*sin(31.*angle+7.*r)+.15*sin(57.*angle-r*11.);
    float limbus=1.-smoothstep(.73,1.03,r);
    vec3 amber=mix(vec3(.46,.137,.027),vec3(1.,.594,.119),veins);
    amber+=vec3(.21,.12,.018)*(1.-smoothstep(.03,.11,abs(r-.53)));
    vec3 eye=mix(vec3(.013,.015,.014),amber,limbus*pupil);
    eye*=.72+.40*lit+.21*irisUV.x;
    eye+=vec3(.47,.61,.69)*(.16*smoothstep(.1,.7,reflection.y)+.42*fres);
    eye+=vec3(.95,.998,1.)*1.34*pow(max(dot(sky,reflection),0.),39.);
    eye+=vec3(1.,.77,.38)*pow(max(0.,dot(reflection,sun)),55.);
    eye+=vec3(1.,.22,.014)*pow(sheen,22.)/(1.+.08*dot(toF,toF));
    // The articulated lids in Rig already close at impact and during blinks.
    eye+=vec3(.91,.98,1.)*(1.-smoothstep(.035,.18,length(irisUV-vec2(-.24,.22))))*.82;
    color=mix(color,eye,globe);
 }
 color=mix(color,vec3(.60,.67,.702),1.-exp(-.009*length(P-cam)));
 o=vec4(color,1.);
}
