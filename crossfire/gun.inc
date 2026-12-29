# The armory uses the survivor's cloth, glass, metal and leather materials.
# One VAO per prop. Each is made of independent grip, slide and magazine parts.
firearms = {}
with np.load(ROOT/'gun.npz') as gun_assets:
    for n in range(1,8):
        firearms[n] = ctx.vertex_array(
            human,
            [(ctx.buffer(gun_assets[f'v{n}'].tobytes()),
              '3f 3f 3f 1f 4f 4f 1f', 'v','vn','dye','kind','bone','weight','ao')],
            ctx.buffer(gun_assets[f'i{n}'].tobytes()))

def drawGun(g,vp,cam,t,fl,mirror):
    if g.preview or not getattr(g,'gear_meshes',None):
        return
    ctx.enable_only(gl.DEPTH_TEST)
    ssmap.use(9)
    noise.use(6)
    up=np.broadcast_to(np.eye(4,dtype='f4'),(24,4,4)).copy()
    for k,parts in g.gear_meshes:
        up[:3]=parts
        if getattr(g.ride,"edition",-1)==12 and k!=g.weapon:continue
        if (first_view(g) or getattr(g.ride,"edition",-1)==12) and k==g.weapon:
            # Anchor the weapon to the camera without drawing the inside of the head.
            look=Y(-g.pan)@X(g.elev)
            inspect=max(0,min(1,getattr(g.exp,"inspect_until",0)-g.t))
            hand=T(*cam)@look@T(.174-.123*g.aim_blend,-.177+.074*g.aim_blend,-.38+.035*g.recoil)@Y(.83*inspect)@Z(-.28*inspect)
            up[:3]=(hand@np.linalg.inv(parts[0]))@parts
        assign(human,vp=vp.T,eyePt=cam,bones=up.transpose(0,2,1))
        mod=g.variants.get(k,0)
        # The added variants share compatible hand grips. Meshes 13–19 are attachments.
        if mod>=13:mod={13:3,14:5,15:3,16:5,17:3,18:12,19:11,20:5,21:4}.get(mod,k)
        firearms[13 if k==6 and 'Machete' in g.gear else mod or k].render()
        if 1<=k<=4:
            if 'Scope' in g.fitted and k!=4: firearms[14].render()
            if 'Magazine' in g.fitted and k==3: firearms[15].render()
            if 'Suppressor' in g.fitted and not mod: firearms[k+15].render()
    assign(human,bones=g.pose.transpose(0,2,1))

with np.load(ROOT/'special.npz') as extra:
    for n in range(8,20):
        firearms[n]=ctx.vertex_array(human,[(ctx.buffer(extra[f'v{n}'].tobytes()),'3f 3f 3f 1f 4f 4f 1f','v','vn','dye','kind','bone','weight','ao')],ctx.buffer(extra[f'i{n}'].tobytes()))
