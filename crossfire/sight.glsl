// Cut a sight window through obstacles in front of the camera. Confine the
// cut to objects between the eye and survivor, preserving scenery beyond.
uniform vec3 focusCam,focusHero;
void clearSight(vec3 worldPoint){
 if(focusHero.y<0.)return;
 vec3 line=focusHero-focusCam,delta=worldPoint-focusCam;
 float t=dot(delta,line)/dot(line,line);
 if(t>=1.)return;
 float fromEye=length(delta);
 float dist=length(delta-line*clamp(t,0.,1.));
 float edge=mix(.47,.76,clamp(t,0.,1.));
 float fade=max(1.-smoothstep(edge,edge+.45,dist),1.-smoothstep(.59,1.08,fromEye));
 fade*=1.-smoothstep(.85,1.,t);
 float stipple=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))));
 if(fade>stipple)discard;
}
