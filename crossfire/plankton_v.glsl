#version 330
in vec2 corner;
uniform mat4 vp;
uniform vec3 cam,origin,swim,target;
uniform float tm,yaw,kind,age;
out vec2 uv;
out float fade;
float hash(float i){return fract(sin(i*74.113+21.12)*3019.112);}
void main(){
    float id=float(gl_InstanceID)+1.;
    vec3 r=vec3(hash(id),hash(id+18.2),hash(id+143.51));
    vec3 p;
    float rad;
    if(kind<.5){
        vec3 box=vec3(23.,11.,23.);
        vec3 move=vec3(.119*tm+.24*sin(r.x*32.+.67*tm),.069*tm+.08*cos(tm*.49+r.y*48.),.18*tm);
        p=cam+mod(box*r-cam+move+.5*box,box)-.5*box;
        fade=.36*(1.-smoothstep(6.2,11.,length(cam-p)))*(.55+.45*sin(tm*.82+r.z*50.));
        rad=.003+.014*r.y;
    }else if(kind<1.5){
        float cycle=mod(tm+r.z*.63,3.36);
        vec3 forward=vec3(sin(yaw),0.,-cos(yaw));
        p=origin+forward*.6+vec3(0.,.09,0.)-.74*swim*cycle;
        p.xz+=(r.xy-.5)*(.115+.46*cycle)+vec2(sin(9.*cycle+r.x*4.),cos(6.*cycle+r.z*7.))*.078;
        p.y+=cycle*(.82+r.z*.63);
        rad=(.009+.029*r.x)*(.85+.3*cycle);
        fade=.87*(1.-smoothstep(1.29,1.96,cycle))*smoothstep(.01,.086,cycle);
    }else if(kind>4.5){
        vec3 f=vec3(sin(yaw),target.y-.045,-cos(yaw));
        vec3 right=vec3(cos(yaw),0.,sin(yaw));
        float range=r.x*5.6;
        p=origin+right*target.x*sign(.5-r.y)+f*range;
        rad=.12+.17*range;
        fade=.124*(1.-r.x)*(1.-r.x);
    }else if(kind>3.5){
        float phi=r.z*6.28;
        p=origin+vec3(cos(phi),0.,sin(phi))*(.63+1.6*r.y+age*.45);
        p.y+=age*(.18+.38*r.x);
        rad=.24+.7*r.y+age*.26;
        fade=.26*(1.-smoothstep(.4,5.,age));
    }else if(kind>2.5){
        float cycle=mod(tm+r.z*3.7,3.7);
        vec3 side=vec3(cos(yaw),0.,sin(yaw));
        p=origin+sign(.5-r.y)*side*target.x;
        p.xz+=(r.xy-.5)*(.24+.26*cycle)+vec2(sin(6.*cycle+r.y*8.),cos(7.*cycle+r.z*8.))*.086;
        p.y+=cycle*(.54+r.x*.8);
        fade=.84*(1.-smoothstep(1.8,3.68,cycle));
        rad=.016+r.z*.029+.005*cycle;
    }else{
        float u=id<22.?.027*r.y:r.y;
        p=mix(origin,target,u)+vec3(0.,age*(.21+.94*r.x),0.);
        p+=(r-.5)*(.063+.26*age+.12*(1.-u));
        fade=.91*(1.-smoothstep(.11,.74,age));
        rad=(.011+.018*r.z)*(1.-.41*age);
    }
    fade*=(1.-smoothstep(-.23,0.,p.y))*smoothstep(.17,.67,distance(cam,p));
    uv=corner;
    gl_Position=vp*vec4(p,1.);
    gl_Position.xy+=corner*vec2(1.,1.778)*rad*1.73;
}
