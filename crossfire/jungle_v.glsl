#version 330
uniform mat4 vp;
uniform float tm,storm;
uniform vec4 creatures[6];
uniform vec3 actor,hip,skull,tail;
in vec3 v,vn,vt,st,dye;
in vec2 motion,slope;
in vec4 rootScale,spin;
out vec3 P,N,Tan,leafColor;
out vec2 uv;
flat out float species;
out float ao;

vec3 turn(vec3 p){
    return vec3(p.x*spin.x-p.z*spin.y,p.y,p.x*spin.y+p.z*spin.x);
}
vec3 nearest(vec3 x,vec3 a,vec3 b){
    vec3 d=b-a;
    return a+d*clamp(dot(x-a,d)/max(.001,dot(d,d)),0.,1.);
}
void main(){
    vec3 local=v;
    if(st.z<.5 && v.y<2.7){
        // Fluted roots taper into the earth outside the solid base.
        float foot=smoothstep(.31,.84,length(local.xz))*(1.-smoothstep(1.2,2.7,v.y));
        local.xz*=1.-.19*foot;
        local.y*=1.-.54*foot;
    }
    P=rootScale.xyz+turn(local)*rootScale.w;
    P.y+=dot(P.xz-rootScale.xz,slope)*(1.-smoothstep(0.,2.65,v.y));
    N=turn(vn);
    Tan=turn(vt);
    float gust=sin(.41*P.x+.54*P.z+1.67*tm)+.39*sin(P.x-P.z+spin.w-2.22*tm);
    P.xz+=vec2(.053,.027)*sin(rootScale.x*.34+rootScale.z*.46+tm*.85)*smoothstep(3.,14.,v.y);
    float flutter=sin(5.7*tm+spin.w*2.+v.z*5.33)*(.11+.23*storm);
    P+=vec3(.84,.21,.37)*motion.y*(gust+flutter);
    N.xz+=motion.y*vec2(.46*gust,flutter);
    P.y+=.33*motion.y*sin(3.45*tm+P.y+spin.w);
    P.xz+=vec2(.22,.09)*storm*gust*motion.y;
    // Trunk flex transfers a passing animal's weight up through the canopy.
    vec2 gap=rootScale.xz-hip.xz;
    if(v.y>2.4 && dot(gap,gap)<17.){
        float shake=(1.-smoothstep(.6,4.1,length(gap)))*smoothstep(2.4,9.,v.y);
        P.xz+=shake*(gap*.083+vec2(.104,.06)*sin(tm*13.+spin.w+v.y*.27));
    }
    if(st.z>1.5 && st.z<7.5 && v.y<2.4 && distance(P.xz,actor.xz)<23.){
      for (int i=0;i<6;i++){
         vec2 delta=P.xz-creatures[i].xz;
         float r=creatures[i].w;
         if (r<.1 || dot(delta,delta)>r*r || abs(creatures[i].y-P.y)>2.3)continue;
         float strength=.64*(1.-smoothstep(.14,r,length(delta)))*smoothstep(.06,.72,v.y);
         P.xz+=delta*strength/max(.12,length(delta));P.y-=strength*.38;
      }
    }
    if(actor.y>-.5 && st.z>1.5 && st.z<7.5 && v.y<2.4){
        vec2 fall=P.xz-actor.xz;
        float radius=length(fall);
        float nearBody=(1.-smoothstep(.14,.73,radius))*(1.-smoothstep(.75,1.6,abs(P.y-actor.y)));
        float bend=nearBody*.48*smoothstep(.06,.72,v.y);
        P.xz+=fall*bend/max(radius,.083);
        P.y-=bend*.38;
    }
    if(st.z>1.5 && st.z<7.5 && length(P.xz-hip.xz)<10.){
        vec3 hips=hip-vec3(0.,2.1,0.);
        vec3 delta=P-nearest(P,hips,skull);
        vec3 sweep=P-nearest(P,hips,tail);
        float bend=1.-smoothstep(.58,1.99,length(delta));
        float flick=1.-smoothstep(.3,1.29,length(sweep));
        if(flick>bend){delta=sweep;bend=flick;}
        bend*=smoothstep(.05,.81,v.y);
        P.xz+=.67*bend*delta.xz/max(.22,length(delta.xz));
        P.y-=bend*(.32+.31*min(v.y,1.3));
    }
    uv=st.xy;
    species=st.z;
    ao=motion.x;
    leafColor=dye*spin.z;
    gl_Position=vp*vec4(P,1.);
}
