def exposed_lanes(x, z, lanes, spans):
    # A span carries its own road markings. Keep drive traction unchanged
    # while removing asphalt from the sloping riverbed below each deck.
    if not spans:
        return lanes
    visible = lanes.copy()
    for a, b, w, d, *_ in spans:
        cols = abs(x[0] - a) < w
        rows = abs(z[:, 0] - b) < d
        visible[np.ix_(rows, cols)] = 26
    return visible


def terrainMesh():
    n = land.N
    p = ctx.program(
        vertex_shader=shader("terrain_v"), fragment_shader=shader("terrain_f")
    )
    x, z = np.meshgrid(land.AXIS, land.AXIS)
    y = land.BED
    dz, dx = np.gradient(y, 0.25)
    shade = np.ones_like(x)

    def cast(a, b, rx, rz, power):
        i, j = int((a + 56) * 4), int((b + 56) * 4)
        u, v = int(rx * 8) + 1, int(rz * 8) + 1
        k = np.s_[max(0, j - v) : j + v, max(0, i - u) : i + u]
        shade[k] *= 1.0 - power * np.exp(
            -(((x[k] - a) / rx) ** 2) - ((z[k] - b) / rz) ** 2
        )

    for a, b, r in jungle.TREES:
        cast(a, b, r + 1.0, r + 1.0, 0.57)
        cast(a - 2, b + 3.0, 3.7, 4.1, 0.24)
    for a, b, r in jungle.BUSHES:
        cast(a, b, r + 0.32, r + 0.32, 0.44)
    for a, b, w, d, ang, lo, hi in nav.boxes:
        if lo > 5.0:
            continue
        u = abs((x - a) * cos(ang) + (z - b) * sin(ang))
        v = abs((z - b) * cos(ang) - (x - a) * sin(ang))
        shade *= 1.0 - 0.61 * np.exp(
            -4 * (np.maximum(0, u - w) ** 2 + np.maximum(0, v - d) ** 2)
        )
    lane=island.sample(x,z,island.LANE)
    g = np.dstack((x, y, z, -dx, -dz, shade,lane)).astype("f4")
    o = np.arange(n * n, dtype="i4").reshape(n, n)[:-1, :-1].ravel()
    idx = o[:, None] + np.array([[0, n, 1, 1, n, n + 1]], dtype="i4")
    def vao(attrs,ix,material=p):
        return ctx.vertex_array(material, [(ctx.buffer(attrs), "3f 3f 1f", "pt", "slope","lane")],ctx.buffer(ix))
    packed=getattr(ctx,"fast",False)

    def pages_for(grid, mask, size, inner):
        # All four corners of every quad are included, including the next
        # row/column at a page seam. Keep original winding and vertex values.
        n=len(grid)
        ids=np.arange(n*n,dtype="i4").reshape(n,n)
        face=np.array([0,n,1,1,n,n+1],dtype="i4")
        bounds=[]
        parts=[]
        for row in range(0,n-1,size):
            for col in range(0,n-1,size):
                cut=np.s_[row:row+size,col:col+size]
                cells=ids[:-1,:-1][cut]
                if mask is not None:
                    cells=cells[mask[cut]]
                if not cells.size:
                    continue
                box=grid[row:row+size+1,col:col+size+1,:3]
                low,high=box.min(axis=(0,1)),box.max(axis=(0,1))
                if high[1]<-.012:
                    continue
                indices=cells.reshape(-1,1)+face
                parts.append(indices)
                bounds.append((*low,*high,col-island.CENTER+32,row-island.CENTER+32,indices.size))
        mesh=vao(grid,np.concatenate(parts))
        return ctx.api.indexLand(mesh.id,np.asarray(bounds,"f4"),inner)

    basin=pages_for(g,None,64,True) if packed else vao(g,idx)
    n=island.N
    x,z,y=island.X,island.Z,island.BED
    markings = exposed_lanes(x, z, island.LANE, island.BRIDGES)
    dz,dx=np.gradient(y)
    shade=np.ones_like(x)
    def dab(a,b,r,power):
        radius=int(r*1.75)+1
        i,j=round(a)+island.CENTER,round(b)+island.CENTER
        k=np.s_[max(0,j-radius):j+radius+1,max(0,i-radius):i+radius+1]
        shade[k]*=1.-power*np.exp(-((x[k]-a)**2+(z[k]-b)**2)/(r*r))
    for a,b,r in nav.groves.TREES:
        dab(a,b,r+1.,.62)
        dab(a-1.9,b+2.5,3.85,.24)
    for a,b,r in nav.groves.BUSHES:dab(a,b,r+.36,.41)
    for a,b,h,_ in island.SITES:dab(a,b,10.5,.56)
    for room in nav.province.BUILDINGS:
        dab(room.x,room.z,room.w*1.12,.56)
        dab(room.x-1,room.z+3,room.w*.96,.32)
    g=np.dstack((x,y,z,-dx,-dz,shade,markings)).astype("f4")
    o=np.arange(n*n,dtype='i4').reshape(n,n)
    dry=y>-.04
    cell=np.maximum(abs(x+.5),abs(z+.5))>=56
    cell[:-1,:-1]&=dry[:-1,:-1]|dry[1:,:-1]|dry[:-1,1:]|dry[1:,1:]
    # Absolute triangle topology is identical at each edge. Upload one copy
    # of vertices but retain separately visible index pages around the eye.
    if packed:
        coast=pages_for(g,cell,64,False)
    else:
        coast = []
        attrs = ctx.buffer(g)
        face=np.array([[0,n,1,1,n,n+1]],dtype="i4")
        for a in range(0,n-1,64):
            for b in range(0,n-1,64):
                pages=np.s_[a:a+64,b:b+64]
                cells=o[pages][cell[pages]]
                if not len(cells):continue
                indices=cells[:,None]+face
                batch=ctx.vertex_array(p,[(attrs,"3f 3f 1f","pt","slope","lane")],ctx.buffer(indices))
                coast.append((batch,b-island.CENTER+32,a-island.CENTER+32))
    islands=[]
    outer_material=None
    if hasattr(ctx,"api"):
        import arch
        def outer_ground():
            nonlocal outer_material
            global delta_depth
            delta_depth = water_depth_map(arch.grids[2][0])
            outer_material=ctx.program(vertex_shader=shader("terrain_v"),fragment_shader=shader("outer_f"))
        loaded = set()
        def stream_terrain(i):
            cx,cz=arch.CENTRES[i]
            H,L,U,V=arch.grid(i)
            dz,dx=np.gradient(H,4.)
            markings = exposed_lanes(U+cx, V+cz, L, nav.province.DELTA_SPANS)
            grid=np.dstack((U+cx,H,V+cz,-dx,-dz,np.ones_like(U),markings)).astype("f4")
            n=len(grid)
            o=np.arange(n*n,dtype="i4").reshape(n,n)[:-1,:-1].ravel()
            dry=H>-.04
            o=o[(dry[:-1,:-1]|dry[1:,:-1]|dry[:-1,1:]|dry[1:,1:]).ravel()]
            mesh=vao(grid,o[:,None]+np.array([[0,n,1,1,n,n+1]],dtype="i4"),outer_material)
            islands.append((cx,cz,mesh))
            loaded.add(i)
        arch.loaders.append(outer_ground)
    with np.load(ROOT / "loam.npz") as data:
        loam = tex2(Image.fromarray(data["mat"]))
    loam.anisotropy = 4.0

    def draw(vp, cam, t, fl, hero, dino, mirror,g):
        talons=np.zeros((8,4),'f4')
        for i,(x,z,yaw,when) in enumerate(getattr(g,"rex_imprints",())):
            talons[i]=(x,z,yaw,(.48+.45*g.mud)*(1.-ease(t-when,4.,12.)))
        marks=np.zeros((16,4),'f4')
        for i,(when,x,z,pan) in enumerate(g.tracks):
            side=.116 if int(when*3.125)%2 else -.116
            marks[i]=(x+side*cos(pan),z+side*sin(pan),pan,.73*(1.-ease(t-when,2.,5.)))
        noise.use(3)
        loam.use(4)
        uniforms=dict(
            vp=vp.T,
            cam=cam,
            tm=t,
            flare=fl,
            hero=hero,
            rex=dino,
            grain=3,
            soil=4,
            marks=marks,talons=talons,wetness=g.mud,
            lamp=(g.ride.x,g.ride.z,sin(g.ride.yaw),-cos(g.ride.yaw)) if g.ride and getattr(g.ride,"lights",True) and g.ride.health>40 else (900.,900.,1.,0.),
            mirror=int(mirror),
        )
        if outer_material is not None and arch.active:
            if not mirror:
                for i,(a,b) in enumerate(arch.CENTRES):
                    if i not in loaded and abs(cam[0]-a)<705 and abs(cam[2]-b)<705:
                        stream_terrain(i)
            assign(outer_material,**uniforms)
            for cx,cz,extra in islands:
                if abs(cam[0]-cx)<(705 if not mirror else 550) and abs(cam[2]-cz)<(705 if not mirror else 550):
                    extra.render()
            if abs(cam[0])>745 or abs(cam[2])>745:return
        assign(p,**uniforms)
        if packed:
            planes=np.ascontiguousarray(np.vstack((vp[3]-vp[:3],vp[3]+vp[:3])),dtype="f4")
            if abs(cam[0])<166 and abs(cam[2])<166:
                ctx.api.drawLand(basin,planes,cam[0],cam[2],0)
            ctx.api.drawLand(coast,planes,cam[0],cam[2],(179 if mirror else 282)**2)
            return
        if abs(cam[0])<166 and abs(cam[2])<166:basin.render()
        threshold = (179 if mirror else 282)**2
        for batch,a,b in coast:
            if (a-cam[0])**2+(b-cam[2])**2<threshold:
                batch.render()

    return draw, loam


drawGround, earthTex = terrainMesh()


# Use the same height samples as navigation for depth colour and shore foam.
# One byte spans the useful water column, from 2 m on the bank to 4 m below.
def water_depth_map(heights):
    pixels = np.clip((2 - heights) * 42.5, 0, 255).astype("u1")
    return tex2(Image.fromarray(pixels))


island_depth = water_depth_map(island.BED)
delta_depth = None


def bind_depth(cam):
    if delta_depth is not None and abs(cam[0]) < 430 and cam[2] > 448:
        delta_depth.use(3)
        return 870.0, 1.0 / (209 * 4)
    island_depth.use(3)
    return 0.0, 1.0 / island.N
