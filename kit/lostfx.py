from huntfx import *
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parents[1]/"crossfire")
for key,base,d,edge,shape in [('spino',39,1.72,1.1,.4),('allo',61,1.09,1.15,.55),('deinon',126,.7,1.6,.97),('compy',240,.29,1.42,1.23),('ptera',193,1.33,1.6,1.77),('anky',49,.82,.6,.11),('stego',74,1.21,.87,.16),('para',96,1.82,.51,1.94),('mosa',31,1.68,.73,.29)]:
    vocal(.001,d,.29,[base*.78,base*1.21,base*(1+shape*.4),base,base*.65],[.1,1,.8,.42,.1],[0,1,.88,.66,.3,0],edge,.02,shape)
    if key=='compy':vocal(.31,.167,.13,[210,355,220],[.23,.9,.21],[0,1,.6,0],1.34,-.1,1.4)
    if key in ('spino','mosa'):drops(.02,108,200,1600,.24)
    render(key,d+.61,-21,-5.4)
for name,l,h,fall,pitch in [('magnum',80,6400,.135,92),('smg',168,5120,.063,172),('marksman',44,7600,.186,67),('dart',455,6500,.061,248),('damped',170,2300,.064,155),('bow',270,2560,.094,368),('bang',88,10700,.16,148)]:
    v=T(.85);add(0,wind(v,l,h)*bump(v,.001,fall)*.76+.62*osc(pitch*(np.exp(-v*42)+.57))*bump(v,.001,fall*.77),.44,0,.35)
    if name=='bow':add(.01,osc(559+80*np.exp(-v*32))*bump(v,.001,.12),.16)
    if name=='bang':
        v=T(2.08);add(.03,osc(1862+210*np.exp(-v*6))*bump(v,.01,.44),.07)
    render(name,2.23 if name=='bang' else 1.23,-25 if name in ('bow','dart','damped') else -20,-5)
for name in ('glass','stone','locker','rattle','genny','alarm','rainroof','drip','chirp','decoy','wrench','swish'):
    v=T(1.65)
    if name in ('glass','rattle'):
        for i in range(58):
            a=r(0,.92)**2
            add(a,osc(np.full(len(v),r(1900,9300)))*bump(v,.0005,r(.02,.12)),r(.02,.12)*(1-a),r(-.52,.52))
        if name=='glass':add(0,wind(v,2100,11400)*bump(v,.001,.14),.63)
    elif name=='stone':
        for i in range(16):add(r(.01,.74)**2,wind(v,52,r(220,1830))*bump(v,.001,r(.03,.26)),.2,r(-.42,.42))
    elif name in ('locker','wrench'):
        bolts(.01,.4,.52,6,.14)
        hit(.04,.39,-.14,.45)
        hit(.235,.3,.12,.22)
        girder(.06,340,.52,.14,-.22)
    elif name=='genny':add(0,wind(v,50,300)*(.66+.31*osc(24+v*5))*e(v,[0,1,.78,.76,.42,0]),.32)
    elif name=='rainroof':
        for i in range(4):add(.01,wind(v,620,6100)*(.2+np.maximum(0,drift(v,112))**3)*bump(v,.09,.61),.06,r(-.85,.85))
    elif name=='swish':leaves(.01,1.45,.4,-.17)
    else:
        for j in range(3 if name!='chirp' else 12):
            freq={'chirp':r(1650,2120),'alarm':828,'decoy':573,'drip':r(590,943)}[name]
            d=.032 if name=='drip' else .115 if name=='alarm' else .059
            add(j*(.096 if name=='chirp' else .25),osc(freq*(1+.79*np.exp(-v*22)))*bump(v,.008,d),.095,r(-.6,.6))
    render(name,1.99,-27 if name in ('rainroof','drip','rattle') else -22,-7)
