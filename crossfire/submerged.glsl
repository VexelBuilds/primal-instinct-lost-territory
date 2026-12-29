// View-space depth is converted to metres by the main lens shader. Refract
// only the air beyond the surface, leaving the aiming ray in water untouched.
uniform float immersed,airLeft;
float ripple(vec2 q) {
    vec2 uv=q*.91;
    vec2 a=vec2(cos(uv.y*2.21+.82*tm)+.42*sin(uv.x*4.21+1.42*tm),
                sin(uv.x*2.43-.62*tm)+.41*cos(uv.y*3.7+1.04*tm));
    uv+=.36*a;
    float m=sin(uv.x*4.1+.76*tm)+sin((uv.y+.26*uv.x)*4.63+1.03*tm);
    float b=sin(dot(uv,vec2(-4.9,3.1))-.88*tm)-sin(uv.x+uv.y*3.+tm*.53);
    return .82*exp(-abs(m)*8.)+.62*exp(-abs(b)*11.);
}
vec3 flooded(vec3 c,vec3 dir,vec3 pos,vec3 n,vec2 dt,float z){
    vec3 light=normalize(vec3(.41,.84,-.49));
    float night=clockFX.x;
    float storm=rainPower;
    float sun=(1.-.89*night)*(1.-.51*storm);
    float lens=pow(max(dot(dir,light),0.),13.);
    float path=length(pos-cam);
    float toAir=-cam.y/max(.0001,dir.y);
    float water=min(path,toAir);
    vec3 point=cam+dir*water;
    vec3 inertia=exp(-water*vec3(.128,.058,.044));
    float deep=exp(.061*cam.y);
    float zenith=smoothstep(-.73,1.,dir.y);
    vec3 fill=mix(vec3(.021,.118,.166),vec3(.087,.442,.539),zenith);
    fill*=mix(.32,1.,deep)*(.29+.71*sun);
    fill+=vec3(.125,.279,.24)*lens*sun;
    if(pos.y>0. && dir.y>.0001){
        vec2 st=point.xz;
        vec2 wave=vec2(haze(2.58*st+vec2(.58,-.44)*tm),haze(4.34*st.yx-vec2(.32,.48)*tm))-.5;
        wave+=.38*(textureLod(noiseTex,(st*14.+tm)/512.,0.).gb-.5);
        float aperture=smoothstep(.604,.694,dir.y+.22*wave.x+.14*wave.y);
        vec2 warped=tc+wave*vec2(.058,.101);
        vec3 beyond=texture(color,clamp(warped,.002,.998)).rgb;
        if(cam.y+depth(warped)*(iv*vec4((warped-.5)*vec2(1.,.5625)/f,-1.,0.)).y<0.)beyond=c;
        float glint=smoothstep(.15,.5,wave.x+.4*wave.y);
        vec3 ceiling=mix(vec3(.05,.215,.229),vec3(.375,.676,.648),dir.y+wave.y);
        ceiling+=vec3(.48,.7,.6)*glint;
        c=mix(ceiling,beyond*vec3(.97,1.18,1.24)+vec3(.08,.135,.146),aperture);
        c+=vec3(1.,.96,.74)*(lens*(.26+.77*glint)+.16*ripple(st));
        c*=.21+.79*sun;
    }else{
        float floorLight=exp(.067*pos.y);
        vec2 q=pos.xz-pos.y*light.xz/light.y;
        float rays=ripple(q+.04*pos.y);
        if(cinema.x>1.5 && z<16. && dot(n,light)>.0){
            float shadow=occlusion(pos,light,.028);
            c*=1.-.28*shadow;
            rays*=1.-.86*shadow;
        }
        float flashWater=(.16+.84*max(0.,dot(n,light)))*rays*floorLight*sun;
        float canopy=haze(q*.34+vec2(.06,-.041)*tm);
        c*=vec3(1.,1.12,1.13)*(.234+floorLight*sun*(.77+.67*canopy));
        c+=vec3(.49,.74,.67)*flashWater*(.27+c);
        c+=vec3(.01,.022,.028);
    }
    vec3 see=c*inertia+fill*(1.-inertia);
    // Blue-green fluorescence clings to the basalt and suspended particles.
    if(cam.y < -8. && (cam.z > 1600. || (cam.x>940. && cam.z>740.))){
        float dark=smoothstep(8.,23.,-cam.y);
        float r=distance(pos.xz,vec2(1008.,854.));
        float edge=1.-smoothstep(8.,32.,r);
        float blooms=haze(pos.zy*.94+sin(pos.x))+.17*haze(pos.xy*2.3);
        vec3 algae=vec3(.026,.85,.73)*smoothstep(.76,.96,blooms)*(.9+.25*sin(tm+pos.z));
        see+=dark*inertia*(algae*(.25+.75*edge)+edge*vec3(.02,.115,.118));
        for(int j=0;j<3;j++){
            float range=1.7+float(j)*2.65;
            vec3 field=(cam+dir*range)*1.26;
            vec2 mote=field.xy+vec2(.28*sin(field.z+tm*.68),field.z*.47-tm*.087);
            vec2 cell=floor(mote);
            vec2 seed=textureLod(noiseTex,(cell+.5)/512.,0.).rg;
            vec2 a=fract(mote)-.18-.64*seed;
            float intensity=(1.-smoothstep(.0,.025+.01*seed.x,length(a)))*smoothstep(.57,.82,seed.x);
            see+=dark*vec3(.11,.67,.55)*intensity*smoothstep(range,range+.55,water);
        }
    }
    // Advect a pair of light masks in the same direction as the sunlit
    // crests on the floor. Integrate only to the first opaque object.
    float shafts=0.;
    vec3 stepRay=dir*min(water,25.)/8.;
    vec3 at=cam+stepRay*.47;
    for(int i=0;i<8;i++,at+=stepRay){
        vec2 q=at.xz-at.y*light.xz/light.y;
        float u=haze(q*.51+vec2(.13,-.065)*tm);
        float v=haze(q*1.25-vec2(.08,.028)*tm);
        shafts+=smoothstep(.56,.795,.71*u+.29*v)*exp(.122*at.y);
    }
    see+=vec3(.67,.93,.92)*shafts*(.0067+.015*lens)*min(water,14.)*sun;
    if(beam.w>0.){
        vec3 diff=point-beam.xyz;
        float d=length(diff);
        float cone=smoothstep(.826,.975,dot(beamaim,diff/max(.01,d)));
        see+=cone*(.42+c)*vec3(.88,1.,.81)*exp(-d*.17)*(.65+.88*night);
    }
    if(pointLamp.w>1.5){
        float r=distance(point,pointLamp.xyz);
        see+=vec3(1.,.64,.27)*.92/(1.+r*r*1.85);
    }
    see=see*(1.08-.55*dot(dt,dt))-.014;
    see=mix(see,vec3(.54,.036,.012),smoothstep(.05,.35,dot(dt,dt))*
        clamp(red+.5*(1.-smoothstep(0.,.19,airLeft))*(.83+.17*cos(tm*5.)),0.,.85));
    see+=flash*vec3(.16,.31,.39)+.013*(haze(gl_FragCoord.xy+tm)-.5);
    return clamp(see,vec3(.004),vec3(1.));
}
