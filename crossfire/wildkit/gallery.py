"""Render QA sheet with the in-game renderer and a fixed field camera."""
from pathlib import Path
import os
import math
from PIL import Image
from geometry import X,Y,T,np
import fieldguide
from sim import Encounter
from navigation import surface
os.environ.setdefault("PRIMAL_RES","480")
import renderer as r
class Dummy:
    def play(self,*args,**kwargs): pass
    def update(self,*args,**kwargs): pass
g=Encounter(Dummy())
g.deploy("roam")
g.t=2.7
g.preview=True
g.dx,g.dz=-33,27
g.beastfloor=surface(g.dx,g.dz)
g.fauna=[]
g.storm=0.
g.preview=False
g.hide=(0,)
r.animate(g,1/60)
sheet=Image.new("RGB",(r.W*3,r.H*3))
def camera(g):
    pos=np.array([a.x+dist*math.cos(theta),a.y+h+incline*dist,a.z+dist*math.sin(theta)])
    V=(Y(math.pi/2-theta) @ X(-math.atan(incline))).T
    f=.73
    proj=np.zeros((4,4))
    proj[0,0]=2*f
    proj[1,1]=2*f*r.asp
    proj[2,2]=-1.0002
    proj[2,3]=-.06
    proj[3,2]=-1
    return proj @ V @ T(*-pos),pos,f,V
r.camera=camera
for j,key in enumerate(fieldguide.NAMES):
    g.fauna=[]
    a=g.add_animal(key,0.,-10.,0.)
    a.y=7.4 if key=="ptera" else -.49 if key=="mosa" else 0.
    a.mode="breach" if key=="mosa" else "walk"
    a.phase=1.2
    a.age=.36
    a.speed=1.27
    h=fieldguide.SPANS[key][0]*.49
    theta=.28 if key!="ptera" else 1.01
    incline=.14 if key!="ptera" else -.16
    dist=sum(fieldguide.PROFILES[key][:2])*.94
    if key=="ptera":dist=6.83
    sheet.paste(r.render(g,read=True),(j%3*r.W,j//3*r.H))
sheet.save(Path(__file__).with_name("gallery.jpg"),quality=93)
