"""Shared detail settings. High resolution skinned meshes retain the original joint tables."""
quality = 2
motion_blur = False
lens_focus = True
profile_width = W
hero_vao = humanVAO
rex_vao = ma
close_kits = {}
close_rex, close_hero = ma, humanVAO
relief = _hide

def fine_vao(mesh, key, program, fmt, *attrs):
    return ctx.vertex_array(
        program, [(ctx.buffer(mesh[key+"v"]), fmt, *attrs)], ctx.buffer(mesh[key+"i"])
    )

if (ROOT / "detail.npz").exists():
    with np.load(ROOT / "detail.npz",allow_pickle=False) as meshes:
        close_rex=fine_vao(meshes,"rex",dino,"3f 3f 4f 2f 4f 4f","v","vn","vt","uv","bone","weight")
        close_hero=fine_vao(meshes,"hero",human,"3f 3f 3f 1f 4f 4f 1f","v","vn","dye","kind","bone","weight","ao")
        for kind in _kits:
            if kind+"v" in meshes:
                close_kits[kind]=fine_vao(meshes,kind,_crit,"3f 3f 3f 4f","point0","normal0","pigment","key")
    with np.load(ROOT / "relief.npz",allow_pickle=False) as material:
        channels=material["rgba"]
        h=channels[:,:,0].astype("i2")
        slopes=[np.clip(128+np.roll(h,1,k)-np.roll(h,-1,k),0,255).astype("u1") for k in (1,0)]
        relief=tex2(Image.fromarray(np.dstack((*slopes,channels))))
        relief.anisotropy=4.0
        del h, slopes, channels
    for tx in dtex: tx.anisotropy=4.0

def profile(level,width,blur,focus):
    global quality, motion_blur, lens_focus, profile_width
    quality=int(level)
    motion_blur=bool(blur)
    lens_focus=bool(focus)
    if width!=profile_width and hasattr(ctx,"api"):
        for buf,texture,w in ((main,mtex,width),(mir,rtex,width//2)):
            wh=(w,w*9//16)
            ctx.api.resizeTarget(texture.id,buf.depth_attachment.id,*wh)
            buf.size=texture.size=buf.depth_attachment.size=wh
        profile_width=width

def material_state(g,C):
    global hero_vao,rex_vao
    hero_vao=close_hero if (quality>=1 and not g.ride) or quality>=2 else humanVAO
    d2=(C[0]-g.dx)**2+(C[2]-g.dz)**2
    rex_vao=close_rex if quality and d2<(0,13,24,38)[quality]**2 else ma
    wet=max(g.storm*.86,g.mud)
    relief.use(11)
    assign(dino,relief=11,conditions=(wet,g.t,min(1.,g.speed/9),getattr(getattr(g,"rig",None),"gait",0.)))
    assign(human,travel=(wet, 1.-g.hp/100.,g.run,min(1.,g.driven*.002+g.t*.002)),fatigue=1.-g.stamina)
    assign(_crit,tegu=11,climate=(g.t,wet,quality))

def atmosphere(g,vp,C,f):
    if quality<1:return
    t=g.t
    if g.night>.08 and g.storm<.73 and not expansion.sheltered(g.x,g.z):
        q=trackBits[3]
        motes=np.zeros((len(q),12),"f4")
        for i in (0,2):
            axis=q[:,i]*28.+np.sin(t*.61+q[:,i+2]*6.28)*.47
            motes[:,i]=C[i]+(axis-C[i]+14.)%28.-14.
        motes[:,1]=g.floor+.4+q[:,1]*2.4+.36*np.sin(t*.89+q[:,2]*12.)
        motes[:,6:8]=(.018,-1.)
        motes[:,8:11]=(1.66,1.52,.49)
        motes[:,11]=g.night*(1.-g.storm)*(.53+.47*np.sin(t*2.1+q[:,5]*9.))
        halo=motes.copy()
        halo[:,6]=.19
        halo[:,11]*=.118
        cloud([motes,halo],vp,f,True)
    if quality>1 and not g.preview:
        leaves=[]
        for when,x,y,z,force,k in g.forest_steps:
            dt=t-when
            if not .0<dt<1.5 or y<.04 or (x-C[0])**2+(z-C[2])**2>30**2:continue
            for seed in trackBits[k%9,:5]:
                a=6.28*seed[0]
                level=y+.03+(1.-dt/1.5)*(.7+1.1*seed[1])+.11*sin(15*dt+a)
                leaves.append([x+sin(a)*(.71+dt*.63),level,z+cos(a)*(.72+.33*dt),cos(10*dt+a),.4*sin(dt*7),sin(10*dt+a),.018,.073,.312,.306,.082,.8*sin(dt*2.094)])
        if leaves:cloud([np.array(leaves,"f4")],vp,f)
    if (C[0]-g.dx)**2+(C[2]-g.dz)**2>25**2:return
    q=trackBits[1,:18]
    breath=np.zeros((len(q),12),'f4')
    age=(t*.97+q[:,0])%1.
    origin=.68*g.M[13,:3,3]+.32*g.M[14,:3,3]
    front=np.array([sin(g.head),0.,cos(g.head)])
    breath[:,:3]=origin+front*(.96+age[:,None]*1.3)+(q[:,1:4]-.5)*(.36+age[:,None]*.39)
    breath[:,1]+=age*.14-.17
    breath[:,6]=.145+age*.49
    breath[:,7]=-1.
    breath[:,8:11]=(.73,.79,.78)
    breath[:,11]=(.022+.043*g.storm+.035*g.night)*np.sin(age*3.14)*(.54+.45*cos(t*3.53))
    # Stretch thin films between the opposing tooth rows. Release drops at full gape.
    strands=[]
    if quality>=2:
        upper=g.M[13]@bind[7]
        lower=g.M[14]@bind[8]
        for j,(side,depth) in enumerate([(-1,5.31),(1,5.28),(1,5.45),(-1,5.51)]):
            top=upper[:3,:3]@(np.array([side*.242,4.91,depth])/.0104)+upper[:3,3]
            tip=lower[:3,:3]@(np.array([side*.199,4.254-(depth-5.28)*.65,depth-.43])/.0104)+lower[:3,3]
            gap=np.linalg.norm(tip-top)
            if gap<.21:continue
            age=(t*.92+j*.274)%1.
            extent=min(.85,.18+.67*age)
            delta=tip-top
            if gap>.64:
                delta=delta*(extent*.32/gap)-np.array([.022*cos(t*8+j),.071,0.])
            alpha=(.61 if gap>.55 else .36)*sin(age*3.1416)
            strands.append([*(top+delta*.5),*delta,.0052,1.,.794,.865,.871,alpha])
            strands.append([*(top+delta),0.,-.043,0.,.012,.54,.86,.91,.93,alpha])
    cloud([breath,*([np.asarray(strands,"f4")] if strands else [])],vp,f)
