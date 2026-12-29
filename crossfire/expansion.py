"""Island evacuation corridor. The same construction plan drives cover, sight,
the follow camera, the terrain and the building geometry."""

import numpy as np
import districts

# Half extents around the cleared foundations. Height in metres above water.
PADS = [
    (35, 19, 7.55, 5.8, 3.72),
    (37, -8, 8.1, 9.2, 3.13),
    (-35, 19, 7.55, 5.8, 3.51),
    (-35, -8, 7.8, 8.1, 3.34),
    (-35, -31.8, 8.0, 7.1, 3.3),
]
LAB, CENTRE, CAMP, PEN, PAD, DUCT = (
    (-35, 19),
    (35, 19),
    (-35, -8),
    (37, -8),
    (-35, -31.8),
    (0, 33),
)


def smooth(w):
    w = np.clip(w, 0.0, 1.0)
    return w * w * (3 - 2 * w)


def level(x, z, bed):
    for a, b, w, d, y in PADS:
        k = smooth(1.0 - np.maximum(np.abs(x - a) - w, np.abs(z - b) - d) / 3.65)
        bed += k * (y - bed)
    # Cut a descending approach at each end of a buried concrete gallery.
    k = smooth(
        1.0 - np.maximum((np.abs(x) - 21.4) / 8.4, (np.abs(z - 33.0) - 2.45) / 1.84)
    )
    bed += k * (0.65 - bed)
    # Splash-free service planks and gentle ramps across the north basin.
    k = smooth(
        1.0 - np.maximum((np.abs(x) - 17.0) / 2.8, (np.abs(z + 29.0) - 1.09) / 0.68)
    )
    bed += k * (0.24 - bed)
    return bed


def clearing(x, z):
    d = np.maximum(np.abs(x) - 29.8, np.abs(z - 33) - 2.9)
    d = np.minimum(d, np.maximum(np.abs(x) - 17.9, np.abs(z + 29) - 1.76))
    d = np.minimum(
        d, np.maximum(np.abs(np.abs(x) - 35.0) - 2.48, np.abs(z - 26.0) - 4.12)
    )
    for a, b, w, h, _ in PADS:
        d = np.minimum(d, np.maximum(np.abs(x - a) - w, np.abs(z - b) - h))
    # Low vegetation on footpaths, no tree trunks across the approaches.
    for a, b, c, e in (
        (35, 19, 30, 33),
        (-35, 19, -30, 33),
        (21, 18, 35, 19),
        (-21, 19, -35, 19),
        (35, 19, 37, -8),
        (-35, 19, -35, -31),
        (18, -29, 37, -8),
        (-18, -29, -35, -31),
    ):
        u = np.clip(
            ((x - a) * (c - a) + (z - b) * (e - b)) / ((c - a) ** 2 + (e - b) ** 2),
            0.0,
            1.0,
        )
        d = np.minimum(d, np.hypot(x - a - (c - a) * u, z - b - (e - b) * u) - 1.35)
    return d


def ceiling(x, z):
    if abs(x) < 21.3 and abs(z - 33.0) < 2.63:
        return 4.67
    if abs(abs(x) - 35) < 7.1 and abs(z - 19) < 5.3:
        return 7.54 if x < 0 else 7.75
    if abs(x + 35.0) < 6.94 and abs(z + 12.38) < 2.55:
        return 6.10
    if abs(x)>155 or abs(z)>155:
        import districts2 as p
        b=p.house_at(x,z)
        if b and b.roof not in p.ACTIVE:return p.TAGS[b.roof].lo
        if abs(x+248)<12 and abs(z-177)<5.4 and 24110 not in p.ACTIVE:return 13.4
        if abs(x-254)<11 and abs(z+197)<11 and 24111 not in p.ACTIVE:return 9.5
    return districts.ceiling(x,z)


def sheltered(x, z):
    return ceiling(x, z) < 90.0


# world axis-aligned bounds shared by the scenery and the spatial index.
solids = list(districts.solids)


def solid(x, z, w, d, lo, hi):
    solids.append((x, z, w * 0.5, d * 0.5, 0.0, lo, hi))


def camera(g, pos):
    if getattr(g, "captured", False):
        return pos
    x, z = g.x, g.z
    target = np.array((x, max(0.40, g.floor + 1.17 - 0.22 * g.crouch), z))
    direction = pos - target
    fac = 1.0
    import districts2 as p
    if abs(x)<21 and -100<z<25:
        obstructions=()
    elif abs(x)>155 or abs(z)>155:
        obstructions=((v.x,v.z,v.w,v.d,0.,v.lo,v.hi)
            for key in p.near(x,z,9.) if key not in g.gone and key<p.TREE_START
            for v in (p.TAGS[key],))
    else:
        obstructions=(box for box in solids if p.LEGACY.get(box,-1) not in g.gone) if g.gone else solids
    # Clip against intact tree trunks. Leaf cards already fade along the sight line.
    from itertools import chain
    if 550 < z < 1180 and g.floor < 3.0:
        # The delta decks are generated when the outer islands load, so
        # unlike the original bridges their undersides are outside TAGS.
        obstructions = chain(
            obstructions,
            ((a, b, w, d, 0, 3.18, 4.0) for a, b, w, d in p.DELTA_SPANS),
        )
    trunks=((v.x,v.z,v.w*.81,v.d*.81,0.,v.lo,v.hi)
            for key in p.near(x,z,8.) if key>=p.TREE_START and key not in g.gone
            for v in (p.TAGS[key],))
    for a,b,w,d,_,lo,hi in chain(obstructions,trunks):
        if abs(x - a) > w + 8 or abs(z - b) > d + 8:
            continue
        # Countertops already use screen-space obstruction fading. Shortening
        # the orbit for waist-high objects would obscure the aiming reticle.
        if hi < g.floor + 1.16:
            continue
        near = 0.0
        far = fac
        for v, u, c, extent in zip(
            target, direction, (a, (hi + lo) * 0.5, b), (w, (hi - lo) * 0.5, d)
        ):
            d1, d2 = (c - extent - v) / (u or 1.0e-8), (c + extent - v) / (u or 1.0e-8)
            near = max(near, min(d1, d2))
            far = min(far, max(d1, d2))
            if near >= far:
                break
        if near < far and near > 0.001:
            fac = min(fac, max(0.19, near - 0.03))
    # Contract immediately, then ease back only once per simulation step.
    last,old,px,pz=getattr(g,"camera_clearance",(-1.,1.,x,z))
    if 0. <= g.t-last < .18 and (x-px)**2+(z-pz)**2 < 6.25:
        fac=min(fac,old+(1.-old)*min(1.,(g.t-last)*10.)+.001)
    g.camera_clearance=(g.t,fac,x,z)
    return pos if fac >= 1.0 else target + direction * fac


# Taller bodies cannot enter the tunnels or the two main interiors.
solid(0, 33, 42.35, 5.54, 4.67, 6.64)
solid(0, 31.15, 1.074, 0.59, 0.7, 2.7)
for k in (-1, 1):
    solid(0, 33 + 2.52 * k, 42, 0.43, -0.26, 7.9)
for x, y in [(-35, 3.51), (35, 3.72)]:
    solid(x, 19, 14.3, 10.8, y + 4.03, y + 4.34)
    for k in (-1, 1):
        for s in (-1, 1):
            solid(x + k * 6.6, 19 + s * 3.29, 0.25, 3.32, 0.0, y + 4.0)
            solid(x + k * 4.06, 19 + s * 4.86, 5.16, 0.25, 0.0, y + 4.0)
    solid(x, 17.0, 2.4, 0.74, 0.0, y + 1.04)
    for k in (-1, 1):
        solid(x + 4.67 * k, 21.85, 1.13, 2.5, 0.0, y + 1.0)
# Camp tents
for k in (-1, 1):
    a = -35 + 3.57 * k
    solid(a, -12.38, 6.55, 5.1, 6.1, 6.64)
    solid(a, -14.81, 6.38, 0.15, 0.0, 6.45)
    for s in (-1, 1):
        solid(a + 3.16 * s, -12.38, 0.155, 4.86, 0.0, 6.3)
        solid(a + 2.13 * s, -9.95, 2.14, 0.16, 0.0, 6.3)
        solid(a + 2.41 * s, -12.51, 1.0, 2.3, 0.0, 3.88)
solid(-35, -6.42, 2.02, 0.85, 0.0, 4.44)
# Pen has a breached gate on the west and south, and a blown-out north wall.
for k in (-1, 1):
    for s in (-1, 1):
        solid(37 + k * 7.6, -8 + s * 5.4, 0.32, 6.45, 0.0, 8.15)
        solid(37 + k * 4.93, -8 + s * 8.55, 5.8, 0.34, 0.0, 8.15)
solid(37, -10.0, 1.86, 0.71, 0.0, 4.12)
solid(-34.6, -31.8, 5.02, 2.43, 0.0, 6.44)
solid(-39.02, -31.8, 4.45, 0.73, 4.4, 5.75)
