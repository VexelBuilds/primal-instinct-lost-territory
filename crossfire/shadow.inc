shadowp = ctx.program(
    vertex_shader="""#version 330
uniform mat4 vp,bones[72];
in vec3 v;in vec4 bone,weight;
void main(){
 ivec4 j=ivec4(bone);mat4 m=weight.x*bones[j.x]+weight.y*bones[j.y]+weight.z*bones[j.z]+weight.w*bones[j.w];
 gl_Position=vp*m*vec4(v,1);
}
""",
    fragment_shader="""#version 330
void main(){}
""",
)
shm = ctx.vertex_array(shadowp, [(mv, "3f 36x 4f 4f", "v", "bone", "weight")], mi)
dmap = ctx.depth_texture((2048, 2048))
dmap.repeat_x = dmap.repeat_y = False
shbuf = ctx.framebuffer(depth_attachment=dmap)


def sun_basis(width, depth):
    n = unit(np.array([0.49, 0.56, -0.86]))
    a = unit(np.cross([0, 1, 0], n))
    b = np.cross(n, a)
    sun = eye()
    sun[:3, :3] = np.array([a / width, b / width, -n / depth])
    return sun


rex_sun = sun_basis(7, 9)


def shpass(M):
    bones = np.ascontiguousarray((M[joints] @ bind).transpose(0, 2, 1), dtype="f4")
    sun = rex_sun @ T(*(-M[7, :3, 3]))
    assign(post,shadowRex=sun.T)
    shbuf.use()
    shbuf.clear()
    assign(shadowp, vp=sun.T, bones=bones)
    shm.render()
    dmap.use(5)
    noise.use(6)
    assign(dino, light=sun.T, bones=bones, dmap=5, noiset=6)
