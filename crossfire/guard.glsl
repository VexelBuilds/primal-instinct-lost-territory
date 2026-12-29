// Limit residual skin overhang after the body sweep and chain rotations.
// Each contact has a finite supporting face, so clear doorways stay open.
uniform int guardCount;
uniform vec3 guardHip;
uniform vec4 guardFaces[36];
vec3 guardSkin(vec3 point) {
    bool bent=false;
    // Correct the second face of a corner before the first face is
    // checked again. Most vertices never need the reverse sweep.
    for(int pass=0;pass<2;++pass) {
      if(pass==1 && !bent)break;
      for (int j=0; j<guardCount; ++j) {
        int i=pass==0?j:guardCount-1-j;
        vec4 face=guardFaces[3*i];
        float gap=dot(face,vec4(point,1.));
        if (gap>=.055) continue;
        vec4 edgeU=guardFaces[3*i+1], edgeV=guardFaces[3*i+2];
        float hipGap=max(.0001,dot(face,vec4(guardHip,1.)));
        float fraction=clamp(-gap/(hipGap-min(0.,gap)),0.,1.);
        vec4 entry=vec4(mix(point,guardHip,fraction),1.);
        vec2 clipped=abs(vec2(dot(edgeU,entry),dot(edgeV,entry)));
        vec2 tip=abs(vec2(dot(edgeU,vec4(point,1.)),dot(edgeV,vec4(point,1.))));
        float edge=min(max(clipped.x,clipped.y),max(tip.x,tip.y));
        float weight=1.-smoothstep(1.,1.06,edge);
        // Ease the final centimetres. No fragment discard, even in the mirror.
        if(weight>0.)bent=true;
        point+=face.xyz*weight*(max(.015-gap,0.)+.01*max(0.,1.-abs(gap-.015)/.04));
      }
    }
    return point;
}
