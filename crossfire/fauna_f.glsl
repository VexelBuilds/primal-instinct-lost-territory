#version 330
uniform float immersed;
uniform vec3 marks;
uniform vec3 cam,flare,dorsal,belly,accent;
uniform float size,seed,shock;
uniform sampler2D scales,tegu;
uniform vec3 climate,vitality;
in vec3 P,N,base,local,ori;
in vec2 uv;
flat in int mat;
out vec4 o;
void main(){
 if(immersed<.5 && P.y<-.022)discard;
 vec3 n=normalize(N),v=normalize(cam-P),l=normalize(vec3(.49,.56,-.86));
 if(dot(n,v)<0.)n=-n;
 vec3 weights=pow(abs(normalize(ori)),vec3(4.));weights/=max(.001,dot(weights,vec3(1)));
 vec3 q=local/size;
 vec4 tx=texture(scales,q.zy*2.3)*weights.x+texture(scales,q.xz*2.3)*weights.y+texture(scales,q.xy*2.3)*weights.z;
 vec4 mottled=texture(scales,(q.zy+vec2(q.x*.76,0.))*.51+seed*.63);
 float sat=tx.b-.52;
 vec3 c=base;
 vec2 hideUV=(q.zy+vec2(.19,.56)*abs(q.x))*1.04;
 vec4 relief=texture(tegu,hideUV);
 float speck=smoothstep(.64,.85,relief.a)*smoothstep(.31,.78,mottled.w);
 float rough=.9;
 float occlusion=1.;
 // Rest-pose masks move with the neck, including during a latch or pounce.
 float face=marks.z*smoothstep(.83,1.04,local.y)*smoothstep(.72,1.,local.z);
 if(mat==0){
    float ventral=smoothstep(.13,.78,-ori.y+.51*(mottled.w-.5)+.24*sat);
    float a=21.*q.z+seed*4.7+abs(q.x)*9.+q.y*2.+(mottled.w-.5)*3.7;
    float bar=smoothstep(-.53,.03,sin(a)-.3*abs(q.x)+.42*ori.y);
    float stripe=smoothstep(.83,.97,sin(a+.24)+.12*mottled.w)*smoothstep(-.39,.55,ori.y);
    c=base*mix(dorsal*(.533+.652*bar),belly,ventral);
    c=mix(c,accent,.35*stripe);
    c*=.69+.691*mottled.w;
    c=mix(c,vec3(dot(c,vec3(.25,.55,.20))),.25+.09*marks.z);
    float variation=fract(.618*vitality.z);
    c*=mix(vec3(.86,.88,.98),vec3(1.02,.98,.79),variation);
    c*=.83+.23*relief.b+.27*speck+.14*relief.a;
    c*=1.-.16*climate.y;
    c=mix(c,vec3(.19,.117,.082)*(.75+relief.a),.52*climate.y*(1.-smoothstep(.04,.38,q.y)));
    float groove=1.-smoothstep(.09,.49,relief.b);
    c*=1.-.23*groove;
    rough=.85-.19*climate.y-.11*relief.b+.12*groove;
    tx.xy+=.79*(relief.xy-.5);
    if(marks.z>.5){
       vec2 orbit=(local.zy-vec2(1.057,1.478))*vec2(10.,14.);
       float socket=1.-smoothstep(.38,1.31,length(orbit)+sat*.25);
       float cheek=1.-smoothstep(.017,.074,abs(local.y-1.432+.07*(local.z-1.12))+.019*sat);
       float jaw=1.-smoothstep(.008,.045,abs(local.y-1.388)+.01*sat);
       float collar=1.-smoothstep(.04,.26,abs(local.z-.56+.41*(local.y-1.11))+.11*sat);
       c=mix(c,dorsal*.42,face*(.55*cheek+.39*jaw));
       occlusion=1.-.57*socket-.31*face*jaw-.32*collar*smoothstep(.77,.99,local.y);
    }
 }else if(mat==8){
    // Broad countershading with broken transverse bars, small rosettes
    // and a wet, reflective film. All features travel with the rest pose.
    float ventral=smoothstep(.11,.78,-ori.y+.18*(mottled.w-.5)+.22*sat);
    float band=sin(6.8*q.z+seed*12.+abs(q.x)*3.7+2.3*q.y+4.9*(mottled.w-.5));
    float bar=smoothstep(-.58,.29,band+.55*ori.y);
    float spots=smoothstep(.48,.82,relief.a)*smoothstep(.27,.64,mottled.w);
    vec3 back=mix(.64*dorsal,dorsal*1.14,bar);
    back=mix(back,accent,(.06+.32*spots)*smoothstep(-.46,.42,ori.y));
    c=base*mix(back,belly,ventral)*(.66+.53*mottled.w+.25*relief.b);
    tx.xy=.65*tx.xy+.35*relief.xy;
    rough=.46+.24*mottled.a;
 }else if(mat==1){
    // Keratin fades into the scales at the roots of the brow and horn.
    c=mix(c,dorsal*(.48+.31*relief.b),face*.58);
    c*=.77+.26*mottled.w+.15*relief.a;
    rough=.73;
 }else if(mat==2){
    float ivory=smoothstep(.18,.49,base.g);
    c*=.61+.31*uv.x+.22*mottled.w;
    c*=mix(vec3(1.,.79,.72),vec3(1.),uv.x*ivory);
    rough=mix(.32,.51,ivory);
 }
 else if(mat==3||mat==4){ rough=.02;}
 else if(mat==6){
    c*=.73+.27*cos(uv.x*24.+uv.y*3.)+.18*sat;
    c=mix(c,accent,.49*smoothstep(.63,.68,uv.x)*(1.-smoothstep(.82,.91,uv.x)));
    c+=.052*(1.-smoothstep(.0,.11,abs(uv.y)));
    // Taper the barb pattern out as it approaches a pixel in width.
    float barb=uv.x*34.-abs(uv.y)*4.;
    c*=.93+.14*sin(barb*6.28)*(1.-smoothstep(.18,.56,fwidth(barb)));
    occlusion=.57+.43*smoothstep(.01,.56,uv.x);
    rough=.83;
 }else if(mat==7){
    c*=.77+.38*mottled.w;
    c=mix(c,vec3(.07,.05,.033),.91*smoothstep(.71,.755,uv.x)*(1.-smoothstep(.84,.90,uv.x)));
    c=mix(c,accent,.89*smoothstep(.43,.67,uv.x)*(1.-smoothstep(.67,.71,uv.x)));
 }
 // Depigmented scars anchored to local coordinates follow the rig.
 if ((mat==0 || mat==8) && marks.x+marks.y>0.06){
   float streak=q.z+.54*q.y+.02*speck+.01*sat-seed*.23;
   float scar=abs(fract(11.3*streak)-.5);
   float band=1.-smoothstep(.085,.175,scar);
   float extent=1.-smoothstep(.13,.21,abs(streak-1.02));
   float fade=smoothstep(.13,.36,abs(ori.x))*(1.-smoothstep(.21,.42,abs(q.y-1.03)));
   c=mix(c,vec3(.67,.532,.396),band*extent*fade*max(.78*marks.y,.48*marks.x));
   float bruise=1.-smoothstep(.2,.35,distance(q.yz,vec2(1.11,.36))+.24*sat);
   c=mix(c,vec3(.175,.051,.035),marks.x*.81*bruise);
 }
 float form=clamp(.67+.33*ori.y,0.,1.);
 vec3 tangent=normalize(cross(n,abs(n.y)<.985?vec3(0.,1.,0.):vec3(0.,0.,1.)));
 n=normalize(n+(tangent*(tx.x-.5)+cross(n,tangent)*(tx.y-.5))*.71*rough);
 float gloss=1.-rough*.72;
 float sheen=pow(max(0.,dot(n,normalize(l+v))),34.+gloss*118.);
 float rim=pow(1.-clamp(dot(n,v),0.,1.),3.);
 c*=1.+sat*rough*.64;
 vec3 ll=mix(vec3(.385,.365,.36),vec3(.91,.986,1.06),.48+.51*n.y);
 vec3 color=c*(ll+.76*max(0.,dot(n,l))*vec3(1.,.94,.81));
 color*=mix(.71,1.,form);
 float fleck=smoothstep(.56,.84,tx.b+.29*mottled.a-.24);
 color*=1.+.169*rough*fleck;
 float bounce=pow(max(dot(reflect(-v,n),normalize(vec3(-.34,.79,.57))),0.),28.);
 color+=vec3(.63,.74,.87)*rough*(.15+.29*climate.y)*bounce;
 
 color+=sheen*gloss*(.38+.69*climate.y)+vec3(.65,.79,1.)*(.10+.12*climate.y)*rim;
 color*=occlusion;
 if(mat==8){
    float film=pow(1.-clamp(dot(n,v),0.,1.),2.);
    float glint=pow(max(0.,dot(reflect(-v,n),normalize(vec3(.04,.91,.26)))),15.);
    color+=vec3(.6,.77,.89)*(.097*film+.147*glint)*(.61+.71*tx.b);
 }
 if(mat==3||mat==4){
    // Joint 7 drives the blink. Only the cornea stays bright in the socket.
    vec3 reflected=reflect(-v,n);
    color=base*.62;
    if(mat==4 && base.b<.45){
       float fiber=.5+.5*sin(23.*atan(ori.y,ori.z+.0001)+ori.x*5.);
       float edge=smoothstep(.23,.89,abs(ori.x));
       color=base*(.31+.61*edge)*(.68+.32*fiber)*(.95-.32*ori.y);
    }
    color+=vec3(.66,.82,1.)*(.12*smoothstep(.18,.81,reflected.y)+.22*rim);
    color+=.87*pow(max(dot(reflected,normalize(vec3(.4,.91,.16))),0.),43.);
    color=mix(dorsal*.72,color,vitality.x);
 }
 vec3 f=flare-P;
 color+=vec3(1.,.24,.081)*(.095+.91*max(0.,dot(n,normalize(f))))*1.54/(1.+.61*dot(f,f));
 color*=.55+.45*smoothstep(.0,.44,P.y);
 color+=shock*vec3(.132,.079,.043);
 color=mix(color,vec3(.60,.67,.702),1.-exp(-.009*length(P-cam)));
 o=vec4(color,1.);
}
