"""Headless smoke tests for the wildlife field guide module."""
from sim import Encounter
from fieldguide import NAMES, RANGES
from navigation import surface
from species import pose
from math import hypot,pi
import numpy as np
import time

class Dummy:
    def play(self,*args,**kwargs): pass
    def update(self,*args,**kwargs): pass

def setup(x=0.,z=2.5):
    g=Encounter(Dummy())
    g.wilds=True
    g.scenario='frontier'
    g.t=11.
    g.x,g.z=x,z
    g.floor=surface(x,z)
    g.dx,g.dz=-26,-28
    g.beastfloor=surface(g.dx,g.dz)
    g.aware=g.sees=g.ground_seen=g.first=False
    g.next("patrol")
    g.broken=True
    g.grace=0.
    g.gone=g.gone.union([0])
    return g

def advance(g,secs,fps=30):
    for i in range(round(secs*fps)):
        g.t+=1./fps
        g.ecology(1./fps)
        yield i

def contacts(fps=30):
    for k in NAMES:
        if k == "mosa":
            # The shallow film in the quarry no longer counts as open water.
            g = setup(208., 34.)
            g.enter_water()
            assert g.swimming
            a = g.add_animal(k, 208., 19., 0.)
        else:
            g=setup()
            a=g.add_animal(k,0,-1.7 if k not in ('para','compy') else .36,0.)
        a.angry=99
        seen_modes=set()
        for i in advance(g,8.,fps):
            if i%8==0:
                assert np.isfinite(pose(a,g.t)).all()
            seen_modes.add(a.mode)
        print(k,g.hp,a.mode,round(a.dist(g.x,g.z),1),[round(v,2) for v in (a.x,a.y,a.z)],seen_modes)
        if k!='para':
            assert g.hp<100,k
        a.sedated=g.t+1.
        for i in advance(g,.85,fps):assert a.mode=="sleep"
        for i in advance(g,1.,fps):assert np.isfinite(pose(a,g.t)).all()
        assert a.mode!="sleep"

def hidden():
    for k in NAMES:
        g=setup()
        g.wild_hidden=True
        a=g.add_animal(k,0,-.5,0.)
        for i in advance(g,4):assert not a.seen
        assert g.hp==100
    g=setup()
    g.wild_hidden=True
    g.dx,g.dz=0.,-5.
    g.yaw=g.head=0.
    g.senses()
    assert g.hidden and not g.sees
    g.rex_sleep=g.t+5.
    g.dinosaur(.03)
    g.rex_sleep=-1.
    g.wild_noise(7.,1.,1,'decoy')
    for i in range(60):
        g.t+=1/30.
        g.dinosaur(1/30)
    assert g.state=='track' and g.clue==(7.,1.)
    print('Hide and decoy checks passed')

def range_check():
    g=setup()
    g.deploy('island')
    print('Population',len(g.fauna))
    for key,sites in RANGES.items():
        g.x,g.z=sites[0]
        g.floor=surface(g.x,g.z)
        g.hp=100
        g.result=''
        start=time.perf_counter()
        for i in advance(g,9.,30):
            if i%30==0:
                for b in g.local_herd:assert np.isfinite(pose(b,g.t)).all()
        print(key,len(g.local_herd),'%.2fms'%((time.perf_counter()-start)*1000/270.), g.hp,g.kills,g.hunts)

if __name__=="__main__":
    hidden()
    range_check()
    for f in (30,60):contacts(f)
