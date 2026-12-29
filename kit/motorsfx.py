"""A seamless blade and water loop from filtered noise, no source recordings."""
import os
from huntfx import *
os.chdir(Path(__file__).resolve().parents[1]/'crossfire')
v=np.arange(5*S)/S
def write_ogg(name,y):
    y=np.stack(y,axis=-1)
    y*=.12/(np.mean(y*y)**.5)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-f','f32le','-ar',str(S),'-ac','2','-i','-','-c:a','libvorbis','-q:a','6','audio/'+name+'.ogg'],input=np.tanh(y).astype('<f4').tobytes(),check=True)
def swirl(l,h):
    phase=rng.uniform(0,2*np.pi,len(v)//2+1)
    freq=np.fft.rfftfreq(len(v),1/S)
    a=np.fft.irfft(np.exp(1j*phase)*(freq>l)*(freq<h))
    return a/a.std()
def drone(d):
    th=twopi*(15.6*v+d+.072*np.sin(twopi*v*.8))
    return (.2+.8*(.5+.5*np.sin(th))**3)*(.53*swirl(44,310)+.12*swirl(300,1800)+np.sin(th*4)+.7*np.sin(th*6))+.095*np.sin(392*twopi*v+np.sin(th*2))
def spray(d):
    return (.7+.15*np.sin(v*twopi*1.6+d)+.19*np.cos(v*twopi*2.6-d))*(swirl(50,320)+.41*swirl(250,2000)+.18*swirl(1200,8550))
write_ogg('whirlybird',[drone(0),drone(.016)])
write_ogg('wake',[spray(.4),spray(-.4)])
