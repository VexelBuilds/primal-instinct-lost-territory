#version 330
in vec3 P,N;
in float ao,road;
uniform vec3 cam,hero,flare,rex;
uniform sampler2D grain,soil;
uniform float tm;
uniform vec4 marks[16],talons[8];
uniform float wetness;
uniform vec4 lamp;
uniform int mirror;
out vec4 o;
float n(vec2 x){return texture(grain,x/512.).r-.5;}
float sq(vec2 x){return dot(x,x);}
void main(){
    if(P.y<-.01)discard;
    vec2 q=P.xz;
    vec3 v=normalize(cam-P);
    vec3 L=normalize(vec3(.49,.56,-.86));
    vec2 r=q+vec2(n(q*.49),n(.64*q))*.2;
    float clump=n(q*.32)+.62*n(r*1.2)+.33*n(q*4.7)+.17*n(q*19.);
    float spots=n(q*1.61+tm*.021)+.7*n(q*4.8)+.46*n(q*12.1)+.25*n(q*31.);
    vec4 b=texture(soil,r*.225);
    vec4 s=texture(soil,vec2(-q.y,q.x)*.101);
    vec3 normal=normalize(N+vec3(b.g-.5,0.,b.b-.5)*.75+vec3(s.b-.5,0.,.5-s.g)*.38);
    float humid=1.-smoothstep(.01,.42,P.y+clump*.16);
    vec3 base=mix(vec3(.275,.218,.164),vec3(.31,.335,.352),smoothstep(-.43,.64,clump+.5*humid));
    float moss=smoothstep(.12,.45,clump+.26*n(r*39.)+.22*b.r)*(1.-humid);
    base=mix(base,vec3(.238,.279,.115),moss);
    base=mix(base,vec3(.438,.315,.141),smoothstep(.14,.81,b.a));
    base*=.31+b.r*.98+s.r*.43;
    float coast=smoothstep(120.,158.,length(q))*(1.-smoothstep(.5,2.4,P.y+clump*.68));
    base=mix(base,vec3(.555,.453,.318)*(.48+.45*b.r+.29*s.r+.11*clump),coast);
    float hard=1.-smoothstep(3.65,4.47,road+.61*clump+.24*spots);
    if(road<5.1){
      // Worn twin centre stripes, patched edges, exposed aggregate, rain-darkened wheel lanes.
      float tyres=1.-smoothstep(.22,.53,abs(abs(road-1.86)-.84)+.06*clump);
      float worn=smoothstep(-.46,.11,spots+.49*clump+.29*b.r);
      float paint=(1.-smoothstep(.046,.107,abs(road-.19)))*worn;
      float line=(1.-smoothstep(.056,.104,abs(road-3.58)))*worn;
      vec3 asphalt=vec3(.153,.166,.174)*(.60+.51*s.r+.26*b.r+.26*spots+.17*clump);
      asphalt*=1.-.2*tyres;
      asphalt+=vec3(.06,.04,.03)*smoothstep(3.01,4.22,road+clump);
      asphalt=mix(asphalt,vec3(.87,.59,.162),.83*paint);
      asphalt=mix(asphalt,vec3(.69,.66,.58),.64*line);
      float mud=smoothstep(108.,124.,q.y)*smoothstep(178.,195.,q.x)*(1.-smoothstep(260.,313.,q.x));
      mud=max(mud,(1.-smoothstep(-303.,-282.,q.x))*smoothstep(-45.,-20.,q.y));
      asphalt=mix(asphalt,vec3(.384,.232,.125)*(.51+clump*.12+s.r*.7+spots*.05)*(1.-.44*tyres),mud);
      humid+=.17*mud;
      base=mix(base,asphalt,hard);
      normal=normalize(mix(normal,N,.7*hard));
      humid+=hard*(.38+.29*tyres);
    }
    // A well-worn runway with paired white threshold markings.
    vec2 strip=abs(q-vec2(-262.,-194.));
    if(strip.x<54. && strip.y<8.55) {
        float paint=max(step(8.04,strip.y),max(step(strip.y,.1)*step(fract(strip.x*.16),.61),
             step(44.,strip.x)*step(strip.x,51.)*step(fract(strip.y*.76),.58)));
        base=mix(vec3(.14,.156,.161),vec3(.85,.843,.776),paint*.87)*(.74+.46*s.r+.12*spots);humid=.54;
    }
    if(length(q-vec2(-351.,74.))<50.) {
        float factor=1.-smoothstep(.1,.64,P.y);
        base=mix(base,vec3(.106,.151,.072)*(.7+spots),factor);humid+=factor*.19;
    }
    float beam=.155+.845*smoothstep(.22,.55,spots+.17*clump);
    float sun=max(0.,dot(normal,L))*beam;
    float occ=ao*(1.-.66*exp(-sq(q-hero.xz)*4.)*exp(-2.*abs(P.y-hero.y)));
    occ*=1.-.41*exp(-.16*sq(q-rex.xz));
    vec3 col=base*(vec3(.73,.815,.855)+vec3(1.28,1.13,.85)*sun)*occ;
    float spec=max(0.,dot(normal,normalize(v+L)));
    col+=vec3(1.,.89,.68)*pow(spec,67.)*beam*(.37+humid*.5)*occ;
    col+=vec3(.28,.35,.38)*pow(max(0.,1.-dot(normal,v)),4.)*(.41+humid)*occ;
    vec3 f=flare-P;
    col+=vec3(1.,.215,.059)*(.23+.56*max(0.,dot(normal,normalize(f))))/(1.+3.6*dot(f,f));
    if(!bool(mirror) && dot(q-hero.xz,q-hero.xz)<440.){
      for(int i=0;i<16;i++){
         vec2 f=q-marks[i].xy;
         if(dot(f,f)>.045 || marks[i].w<.01)continue;
         float cc=cos(marks[i].z),ss=sin(marks[i].z);
         vec2 uv=vec2(dot(f,vec2(cc,ss)),dot(f,vec2(ss,-cc)));
         float sole=1.-smoothstep(.71,1.15,sq((uv-vec2(0,.046))/vec2(.066,.113)));
         float heel=1.-smoothstep(.76,1.1,sq((uv+vec2(0,.094))/vec2(.056,.061)));
         col*=1.-marks[i].w*(.52+.13*sin(uv.y*232.))*max(heel,sole);
      }
    }
    if(!bool(mirror)&&length(P-cam)<33.){
        for(int i=0;i<8;i++){
            vec2 delta=q-talons[i].xy;
            if(talons[i].w<.01||dot(delta,delta)>.57)continue;
            float sn=sin(talons[i].z),cs=cos(talons[i].z);
            vec2 uv=vec2(dot(delta,vec2(cs,-sn)),dot(delta,vec2(sn,cs)));
            float pad=length((uv+vec2(0.,.083))/vec2(.246,.265));
            vec2 toe=vec2(abs(uv.x),uv.y);
            float claw=length((toe-vec2(.0,.283))/vec2(.105-.061*toe.y,.38));
            toe.x-=.63*toe.y;
            float outer=length((toe-vec2(.069,.205))/vec2(.099-.057*toe.y,.289));
            float stamp=min(pad,min(claw,outer))+.09*spots;
            col*=1.+talons[i].w*(1.-.63*hard)*(.22*exp(-81.*pow(abs(stamp-1.09),2.))-.67*(1.-smoothstep(.72,1.1,stamp)));
        }
    }
    if(q.y < -490.){
        col=mix(col,vec3(.73,.78,.83)*(.81+.22*spots),smoothstep(16.,30.,P.y+clump*7.)*smoothstep(970.,1080.,-q.y));
        if(distance(q,vec2(79,-902))<19. || distance(q,vec2(-83,-814))<17.)
           col=mix(vec3(.105,.076,.065),vec3(3.1,.42,.038),smoothstep(.24,.41,spots+clump*.3));
    }
    if(abs(q.x-870.)<10.5 && abs(q.y)<160.)
        col=vec3(.15,.16,.17)*(.84+.24*spots+.15*clump);
    if(q.x>1300. && abs(q.y)<420.) {
        vec2 local=q-vec2(1740.,0.);
        vec2 rr=abs(local);
        float cone=length(local-vec2(128.,-108.));
        float river=abs(local.y+108.-15.*sin(local.x*.046));
        float hot=min(cone-26.,max(40.-local.x,river-4.)) + clump*.66;
        float fire=.56+.30*sin(tm*.98+spots+q.x*.24)+.17*sin(tm*2.+clump);
        vec3 lava=mix(vec3(.18,.013,.003),vec3(3.65,1.,.05),smoothstep(-.52,.44,spots+.6*fire+clump));
        col=mix(col*.73,vec3(.093,.061,.047)*(1.+spots),(1.-smoothstep(53.,115.,cone)));
        col+=.33*vec3(1.,.091,.014)*exp(-.215*max(0.,hot));
        col=mix(col,lava,1.-smoothstep(-.12,.48,hot));
        if(rr.x<11.64 && rr.y<190.){
            float paint=max(step(11.,rr.x),max(step(rr.x,.12)*step(fract(rr.y*.09),.64),
               step(153.,rr.y)*step(rr.y,174.)*step(fract(rr.x*.5),.48)));
            col=mix(vec3(.174,.185,.194),vec3(.92,.91,.82),paint)*
                (.91+.45*spots+.19*clump+.3*sun);
        }
    }
    if(q.y < -1300. && abs(q.x)<420.) {
        vec2 local=q-vec2(0.,-1740.);
        float lake=smoothstep(51.,57.,length(local-vec2(106.,-72.))+.96*clump);
        vec3 crystal=vec3(.74,.85,.93)*(.71+.27*sun+.082*spots+.063*b.r);
        crystal+=vec3(.37,.45,.49)*pow(spec,96.);
        vec3 ice=vec3(.19,.32,.39)*(.67+.53*s.r+.24*clump)+vec3(.33,.41,.52)*pow(spec,17.);
        ice+=vec3(.21,.33,.4)*exp(-33.*abs(n(q*.098)+.05*clump));
        col=mix(ice,mix(col,crystal,smoothstep(.25,.71,normal.y+clump*.16)-hard*.37),lake);
    }
    if(q.y>1300. && abs(q.x)<215.){
        vec2 st=abs(q-vec2(0.,1740.));
        float paint=max(step(abs(st.x-12.),.125),step(st.x,.113)*step(fract(st.y*.11),.61));
        vec3 steel=vec3(.172,.193,.194)*(.79+.35*spots+.26*sun+.23*b.r);
        steel*=1.-.24*step(.972,fract(q.y*.26));
        col=mix(steel,vec3(.878,.815,.642),.8*paint);
    }
    if(abs(q.x+870.)<400. && abs(q.y-870.)<400.) {
        col=mix(vec3(.114,.193,.052),vec3(.323,.39,.148),clamp(.55+clump+.4*spots,0.,1.))*
            (.78+.44*b.r+.88*sun);
    }
    col*=1.-.19*wetness*(.75+.25*clump);
    if(coast>0. && P.y<.22)col+=vec3(.49,.53,.47)*coast*(1.-smoothstep(.03,.12,abs(P.y-.038-.05*sin(tm*2.4+q.x*.4+q.y*.6))))*(.45+spots);
    // The two dipped beams spread over the aggregate, especially in the rain.
    vec2 gap=q-lamp.xy;
    float ahead=dot(gap,lamp.zw)-1.48;
    if(ahead>0.&&ahead<16.){
        float across=abs(dot(gap,vec2(-lamp.w,lamp.z)));
        float spread=(across-.69)/(.29+ahead*.245);
        float footprint=exp(-.89*spread*spread)*smoothstep(0.,1.9,ahead)*(1.-smoothstep(3.,16.,ahead));
        col+=vec3(.213,.173,.109)*footprint*(.43+base.r*2.26+.37*humid);
    }
    float d=length(P-cam);
    col=mix(col,vec3(.49,.57,.61),1.-exp(-.0057*d-.000034*d*d));
    o=vec4(col,1.);
}
