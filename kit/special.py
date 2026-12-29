"""Build seven worn field equipment meshes from the model kit, in metres.
All parts are original game props. Origin is the gripping hand. Forward is -Z.
"""

import sys
from pathlib import Path
import numpy as np
from math import sin, cos, pi

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "kit"))
from kit import Mesh

out = root / "crossfire" / "special.npz"

black = "#192025"
gun = "#384047"
light = "#616e72"
grey = "#262f32"
rubber = "#24201c"
lens = "#173e49"
red = "#c4431b"
brass = "#d5a34c"
stock = "#795743"
olive = "#626448"
case, slide, mag = "hip", "spine", "chest"


def RX(a):
    return np.array(((1, 0, 0), (0, cos(a), -sin(a)), (0, sin(a), cos(a))))


def b(x, y, z, w, h, l, c=gun, a=0, bone=case, mat="metal", bevel=0.0035):
    m.box((x, y, z), (w, h, l), c, mat, bone, RX(a), bevel)


def t(y, z, end, r, c=gun, x=0, bone=case, mat="metal", n=12):
    m.tube([(x, y, z), (x, y, end)], r, c, mat, bone, n=n)


def tube(p, r, c=gun, bone=case, mat="metal", n=9):
    m.tube(p, r, c, mat, bone, n=n)


def screw(y, z, r=0.004, x=0.024):
    tube([(-x, y, z), (x, y, z)], r, light)
    tube([(-x - 0.0002, y, z), (x + 0.0002, y, z)], r * 0.55, black)


def rails(y, z, n, bone=case):
    b(0, y, z, 0.026, 0.008, n * 0.011, black, bone=bone)
    for j in range(n):
        b(
            0,
            y + 0.006,
            z + (j - n * 0.5) * 0.011,
            0.033,
            0.009,
            0.007,
            gun,
            bone=bone,
            bevel=0.001,
        )


def guard():
    tube(
        [
            (0, 0.035, 0),
            (0, 0.015, -0.025),
            (0, 0.015, -0.054),
            (0, 0.021, -0.063),
            (0, 0.062, -0.063),
        ],
        0.005,
        black,
    )
    tube([(0, 0.052, -0.041), (0, 0.035, -0.034), (0, 0.024, -0.038)], 0.004, gun)


def handle():
    b(0, 0, 0, 0.041, 0.139, 0.054, black, -0.24, mat="plastic", bevel=0.012)
    b(0, -0.027, 0.006, 0.044, 0.070, 0.056, rubber, -0.24, mat="rubber")
    for j in range(7):
        b(
            0,
            -0.052 + j * 0.009,
            0.013 - j * 0.0022,
            0.046,
            0.005,
            0.058,
            grey,
            -0.24,
            mat="rubber",
        )
    guard()


def barrel(y, z, end, r, c=grey):
    t(y, z, end, r, c)
    t(y, end, end - 0.004, r * 1.05, light)
    t(y, end, end - 0.0045, r * 0.76, "#06080b", mat="rubber")


def short(flare):
    handle()
    if flare:
        b(0, 0.048, -0.037, 0.050, 0.059, 0.156, red, mat="plastic")
        barrel(0.078, 0.022, -0.191, 0.033, red)
        for z in [-0.027, -0.048, -0.169]:
            t(0.078, z, z - 0.014, 0.0345, black)
        b(0, 0.093, -0.101, 0.025, 0.035, 0.069, "#f1831e")
        b(0, 0.084, 0.046, 0.018, 0.029, 0.033, black, -0.32)
        screw(0.036, -0.017, 0.007, 0.026)
    else:
        b(0, 0.049, -0.070, 0.047, 0.042, 0.185, black, mat="plastic")
        b(0, 0.080, -0.065, 0.043, 0.042, 0.210, gun, bone=slide, bevel=0.006)
        b(0, 0.102, 0.026, 0.044, 0.014, 0.012, black, bone=slide)
        b(0, 0.104, -0.155, 0.007, 0.013, 0.011, red, bone=slide)
        for j in range(7):
            b(
                0,
                0.077,
                0.025 - 0.007 * j,
                0.044,
                0.030,
                0.003,
                grey,
                0.21,
                slide,
                bevel=0.001,
            )
        screw(0.039, 0.017)
        for s in [-1, 1]:
            m.ell(
                (s * 0.016, 0.105, 0.033),
                (0.003, 0.003, 0.0015),
                "#f1ce84",
                "plastic",
                slide,
                8,
                4,
            )
        b(0.022, 0.081, -0.059, 0.003, 0.021, 0.050, black, bone=slide)
        b(0.023, 0.084, -0.06, 0.003, 0.014, 0.041, light)
        barrel(0.081, -0.066, -0.178, 0.013, light)
        t(0.05, -0.148, -0.163, 0.009)
        b(0, -0.01, 0.002, 0.033, 0.131, 0.042, grey, -0.24, mag)
        b(0, -0.076, 0.018, 0.047, 0.016, 0.062, gun, -0.24, mag)
        rails(0.025, -0.114, 6)


def butt(c):
    tube([(0, 0.061, 0.032), (0, 0.055, 0.139), (0, 0.056, 0.283)], 0.024, grey)
    b(0, 0.061, 0.203, 0.052, 0.041, 0.163, c, 0.04, bevel=0.011, mat="plastic")
    b(0, 0.029, 0.240, 0.046, 0.083, 0.094, c, -0.12, bevel=0.010, mat="plastic")
    b(0, 0.009, 0.274, 0.051, 0.127, 0.048, c, -0.11, mat="plastic", bevel=0.008)
    b(0, 0.009, 0.303, 0.055, 0.132, 0.021, rubber, -0.11, mat="rubber")
    tube([(0, 0.032, 0.080), (0, -0.033, 0.256)], 0.014, c, mat="plastic")
    b(0, 0.021, 0.206, 0.052, 0.021, 0.039, black)
    for j in range(3):
        b(0, 0.040, 0.213 + 0.017 * j, 0.049, 0.030, 0.010, rubber, -0.19)
    screw(-0.02, 0.277, 0.005, 0.028)


def optic(scoped):
    for z in [-0.001, -0.113]:
        b(0, 0.123, z, 0.035, 0.043, 0.023, black)
    if scoped:
        t(0.148, 0.033, -0.209, 0.021, grey, n=20)
        for a, bz, r in [
            (0.065, 0.008, 0.031),
            (0.013, -0.021, 0.027),
            (-0.125, -0.155, 0.024),
            (-0.196, -0.268, 0.046),
        ]:
            t(0.148, a, bz, r, black, n=20)
            t(0.148, bz + 0.009, bz, r + 0.0015, light, n=20)
        t(0.148, -0.152, -0.202, (0.022, 0.045))
        t(0.148, 0.066, 0.065, 0.024, lens, mat="glass")
        t(0.148, -0.269, -0.267, 0.039, lens, mat="glass")
        for i in range(3):
            t(0.148, 0.058 - i * 0.012, 0.052 - i * 0.012, 0.0325, gun)
        tube([(0, 0.127, -0.066), (0, 0.186, -0.066)], 0.018, grey)
        screw(0.146, -0.066, 0.016, 0.035)
    else:
        b(0, 0.134, -0.039, 0.046, 0.037, 0.098, gun)
        t(0.153, -0.009, -0.092, 0.024, grey)
        for z in [-0.008, -0.093]:
            t(0.153, z, z - 0.003, 0.020, lens, mat="glass")
        t(0.153, -0.006, -0.009, 0.002, red)
        screw(0.141, -0.053, 0.007, 0.031)


def long(k):
    wood = k == 2
    c = stock if wood else ("#866c49" if k == 3 else olive)
    handle()
    butt(c)
    b(0, 0.061, -0.073, 0.047, 0.072, 0.219, c if k == 3 else gun, bevel=0.007)
    b(0, 0.038, -0.038, 0.045, 0.023, 0.121, grey)
    b(0.023, 0.07, -0.066, 0.004, 0.026, 0.092, black)
    b(0.025, 0.071, -0.066, 0.004, 0.021, 0.079, light, bone=slide)
    for z in (-0.025, 0.011, -0.119):
        screw(0.045, z, 0.004, 0.026)
    if wood:
        b(0, 0.072, 0.080, 0.051, 0.048, 0.119, c, 0.05, mat="plastic")
        for j in range(4):
            z = -0.022 - j * 0.025
            tube([(-0.032, 0.025, z), (-0.032, 0.091, z)], 0.0102, red)
            tube([(-0.032, 0.083, z), (-0.032, 0.097, z)], 0.0108, brass)
            tube([(-0.032, 0.041, z), (-0.032, 0.062, z)], 0.0112, black)
        b(0, 0.094, -0.322, 0.011, 0.006, 0.421, light)
        barrel(0.075, -0.16, -0.564, 0.019, grey)
        t(0.038, -0.163, -0.501, 0.016)
        t(0.038, -0.47, -0.49, 0.018, black)
        b(
            0,
            0.040,
            -0.270,
            0.053,
            0.054,
            0.166,
            c,
            bone=slide,
            bevel=0.017,
            mat="plastic",
        )
        for i in range(11):
            b(
                0,
                0.037,
                -0.213 - i * 0.012,
                0.055,
                0.052,
                0.0055,
                "#493425",
                bone=slide,
                bevel=0.002,
            )
        b(0, 0.097, -0.541, 0.005, 0.008, 0.009, red)
        b(0, 0.057, -0.471, 0.026, 0.069, 0.014, black)
        return
    b(0, 0.018, -0.117, 0.044, 0.043, 0.077, gun, -0.06)
    if k == 3:
        for i in range(3):
            b(
                0,
                -0.026 - i * 0.055,
                -0.121 - i * i * 0.006,
                0.032,
                0.066,
                0.066,
                grey,
                0.10 + 0.17 * i,
                mag,
            )
            for j in [-1, 0, 1]:
                b(
                    0,
                    -0.026 - i * 0.055,
                    -0.121 - i * i * 0.006 + j * 0.017,
                    0.035,
                    0.064,
                    0.005,
                    gun,
                    0.10 + 0.17 * i,
                    mag,
                    bevel=0.002,
                )
        b(0, -0.160, -0.156, 0.038, 0.012, 0.078, black, 0.53, mag)
    else:
        b(0, -0.028, -0.115, 0.037, 0.084, 0.069, black, bone=mag)
        b(0, -0.07, -0.115, 0.041, 0.016, 0.073, grey, bone=mag)
    b(0, 0.069, -0.302, 0.054, 0.063, 0.255, c, bevel=0.012)
    rails(0.102, -0.187, 39 if k == 3 else 27)
    for j in range(9):
        b(0, 0.075, -0.218 - j * 0.022, 0.055, 0.012, 0.016, black, bevel=0.004)
    b(0, 0.034, -0.292, 0.047, 0.017, 0.213, grey)
    for j in range(6):
        b(0, 0.032, -0.246 - j * 0.013, 0.055, 0.025, 0.008, black)
    barrel(0.071, -0.407, -0.569 if k == 3 else -0.706, 0.015, black)
    if k == 3:
        t(0.071, -0.533, -0.570, 0.020, grey)
        for j in range(3):
            b(0, 0.071, -0.540 - j * 0.010, 0.041, 0.016, 0.006, black)
        tube([(0, 0.088, -0.411), (0, 0.146, -0.411)], 0.008)
    else:
        t(0.071, -0.579, -0.706, 0.026, grey)
        for j in range(5):
            t(0.071, -0.589 - j * 0.008, -0.593 - j * 0.008, 0.027, gun)
        b(0, 0.009, -0.395, 0.048, 0.045, 0.028, grey)
        for s in [-1, 1]:
            t(0.013, -0.40, -0.65, 0.009, grey, 0.017 * s)
    optic(k == 4)


def knife():
    t(0, 0.062, -0.079, 0.019, rubber)
    for i in range(11):
        t(0, 0.056 - 0.012 * i, 0.050 - 0.012 * i, 0.0205, grey)
    b(0, 0, -0.069, 0.028, 0.081, 0.013, gun)
    for side in [-1, 1]:
        for sign in [-1, 1]:
            p = [
                (0.006 * side, 0, -0.071),
                (0, 0.022 * sign, -0.071),
                (0.005 * side, 0, -0.211),
                (0, 0.021 * sign, -0.200),
                (0, -0.002, -0.293),
            ]
            m.mesh(
                p,
                [(0, 1, 2), (1, 2, 3), (2, 3, 4)],
                "#b0b6b0" if sign == 1 else "#72787c",
                "metal",
                case,
            )
    b(0, 0, 0.059, 0.032, 0.041, 0.019, brass)


def smoke():
    tube([(0, -0.066, 0), (0, 0.062, 0)], 0.036, olive, n=16)
    for a in (-0.066, 0.054):
        tube([(0, a, 0), (0, a + 0.009, 0)], 0.038, grey, n=16)
    tube([(0, 0.057, 0), (0, 0.080, 0)], 0.021, gun)
    tube([(0, 0.079, 0), (0.039, 0.079, 0), (0.041, -0.031, 0)], 0.007, light)
    tube([(0, -0.026, 0), (0, -0.011, 0)], 0.037, "#d68628")
    m.tube(
        [
            (0, 0.065 + 0.017 * cos(a), -0.027 + 0.017 * sin(a))
            for a in np.arange(16) * pi / 8
        ],
        0.0025,
        light,
        "metal",
        case,
        n=7,
        closed=True,
    )


data={}
for k in range(8,20):
    m=Mesh()
    if k==8:
        handle();guard()
        barrel(.081,-.043,-.216,.017,light)
        t(.068,.022,-.057,.035,grey,n=18)
        for j in range(6):
            t(.068+.022*sin(j*pi/3),.024,-.059,.009,brass,.022*cos(j*pi/3))
        b(0,.09,-.089,.021,.026,.204,light)
        b(0,.111,-.193,.006,.009,.018,red)
    if k==9:
        handle(); guard()
        b(0,.064,-.105,.066,.095,.33,grey)
        b(0,.066,-.054,.069,.053,.199,olive)
        b(0,-.04,-.114,.038,.168,.052,gun,bone=mag)
        barrel(.071,-.217,-.341,.019)
        for j in range(9):t(.071,-.189-j*.012,-.197-j*.012,.038,black)
        rails(.119,-.09,17)
        for x in (-.024,.024):
            tube([(x,.071,.051),(x,.071,.244),(x,-.025,.241)],.008,gun)
    if k==10:
        long(4)
        barrel(.071,-.70,-.892,.016)
        t(.071,-.838,-.894,.031,grey)
        for s in (-1,1):
            tube([(s*.018,.04,-.28),(s*.06,.012,-.55)],.009,black)
            tube([(s*.02,.039,-.31),(s*.056,-.007,-.55)],.004,light)
    if k==11:
        handle();guard();butt(black)
        b(0,.058,-.15,.055,.072,.4,olive)
        barrel(.071,-.2,-.676,.021,light)
        t(.038,-.148,-.434,.031,'#cb703b')
        t(.038,-.31,-.36,.032,black)
        t(.071,-.46,-.5,.023,grey)
        optic(True)
        for z in [-.01,-.036,-.062]:tube([(.036,.02,z),(.036,.08,z)],.011,brass)
    if k==12:
        handle();butt(olive);guard()
        b(0,.046,-.221,.063,.055,.57,grey)
        t(.079,.023,-.567,.005,stock)
        t(.079,-.53,-.582,.009,light)
        for x in (-1,1):
            for i in (.045,.079):
                tube([(0,i,-.458),(.192*x,i,-.399),(.345*x,i,-.235)],.013,olive)
            tube([(.345*x,.062,-.235),(0,.078,.009)],.0025,light)
            tube([(.345*x,.036,-.235),(.345*x,.089,-.235)],.024,black)
        optic(False)
    if k==13:
        knife()
        b(0,.002,-.25,.009,.059,.341,gun)
        b(0,-.028,-.268,.006,.006,.31,light)
        b(0,0,-.42,.008,.061,.046,light,-.3)
    if k==14:optic(True)
    if k==15:b(0,-.133,-.11,.038,.125,.061,grey,bone=mag)
    if k>=16:
        y,z=[(.081,-.181),(.075,-.566),(.071,-.574),(.071,-.711)][k-16]
        t(y,z+.02,z-.139,.025,black)
        for j in range(6): t(y,z-.011*j,z-.011*j-.005,.026,gun)
    v,i=m.arrays()
    data[f'v{k}']=np.column_stack([v,np.full(len(v),.94)]).astype("f4")
    data[f'i{k}']=i
np.savez_compressed(out,**data)
