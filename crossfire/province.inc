"""Interface between frozen district meshes and the physical damage state."""

def _make_province():
    fragment=shader("district_f").replace("(.5-q.y+y)/16.","(.5-q.y+y)/64.").replace(
        "uniform float tm;", "uniform float tm,current;").replace(
        "vec3 rgb=col*(light+geo)", "if(id>=7&&id<=9){ geo*=current; col*=.21+.79*current; } vec3 rgb=col*(light+geo)")
    prog=ctx.program(vertex_shader=shader("district_v"),fragment_shader=fragment)
    with np.load(ROOT/"province.npz") as source:
        rows=source["rows"]
        labels=tex2(Image.fromarray(source["signs"]))
        shade=[tex2(Image.fromarray(mask)) for mask in source["ao"]]
        env,counts=source["env"].tolist(),source["counts"].tolist()
    blank=tex2(Image.fromarray(np.zeros((8,8),"u1")))
    packets=[]
    i=0
    for (x,y,z,r,a,b,c,room),count in zip(env,counts):
        batches=[]
        packet=rows[i:i+count]
        i+=count
        for k,primitive in enumerate(islandPrimitives):
            data=packet[packet[:,0]==k]
            if not len(data):continue
            owners=data[:,1].astype("i4")
            near=data[:,2]==0
            src=np.ascontiguousarray(data[:,3:])
            stream=ctx.buffer(src,dynamic=True)
            vao=ctx.vertex_array(prog,[(primitive,"3f 3f","p","n"),(stream,"3f 3f 3f 3f 3f 3f/i","at","ex","ey","ez","paint","data")])
            batches.append([vao,stream,src,owners,near,len(src),int(near.sum())])
        contact=shade[int(room)] if room>=0 else blank
        center=np.array([x,y+3,z,1.])
        packets.append([center,r,(x,y,z),(a,b,c),int(room),contact,batches,(),frozenset()])
    def draw(g,vp,cam,t,fl,focus,mirror):
        districts2.sync(g)
        labels.use(5)
        noise.use(2)
        assign(prog,tm=t,cam=cam,vp=vp.T,flare=fl,noiseTex=2,stencil=5,focusCam=cam,focusHero=(0.,-1.,0.) if mirror else focus,contact=6)
        ax,ay=1.+abs(vp[0,:3]).sum(),1.+abs(vp[1,:3]).sum()
        for packet in packets:
            center,r,base,dims,room,contact,batches,damage,seen=packet
            ds=(base[0]-cam[0])**2+(base[2]-cam[2])**2
            if ds>((111 if mirror else 166)+r)**2:continue
            x,y,_,w=vp@center
            if w< -r or abs(x)>w+ax*r or abs(y)>w+ay*r:continue
            if seen!=g.gone:
                current=tuple(k for k in g.gone if 10000<=k<30000)
                if current!=damage:
                    for batch in batches:
                        vao,stream,src,owners,near,*_=batch
                        live=~np.isin(owners,current)
                        batch[5]=int(live.sum())
                        batch[6]=int((live&near).sum())
                        if batch[5]:stream.write(src[live])
                    packet[7]=current
                packet[8]=g.gone
            electric=room<0 or room not in g.dark
            lamps=(.85,.86,.74) if electric else (.074,.119,.14)
            contact.use(6)
            assign(prog,base=base,dims=dims,lamps=lamps,current=1. if electric else 0.)
            for batch in batches:
                count=batch[5 if ds<3050 and not mirror else 6]
                if count:batch[0].render(instances=count)
    return draw

drawProvince=_make_province()
