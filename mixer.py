import numpy as np
from contextlib import ExitStack
import soundcard as sc
import threading, subprocess
import imageio_ffmpeg
from audio_filters import AudioFilters

DEFAULT={'device':'','gain':1.0,'mute':False,'gate':0.0,'compress':False,'limit':0.95,'gain_db':0.,'noise_reduction':0,'compress_db':-12.,'ratio':4.,'delay_ms':0}
class Mixer:
    def __init__(self, settings):
        self.settings=settings
        for name in ('mic','desktop','alerts'):
            settings[name]={**DEFAULT,**settings.get(name,{})}
        self.levels={'mic':0.,'desktop':0.,'alerts':0.}
        self.filters={n:AudioFilters() for n in self.levels}; self.lock=threading.Lock(); self.clip=None; self.offset=0; self.generation=0; self.active=False
        settings['alerts'].setdefault('monitor',False)
    def stop_alert(self):
        with self.lock:
            self.generation+=1; self.clip=None; self.offset=0
    def play_alert(self,path,volume,duration):
        self.stop_alert()
        with self.lock: token=self.generation
        def decode():
            try:
                raw=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',path,'-t',str(min(20,max(1,duration))),'-f','f32le','-ar','48000','-ac','2','pipe:1'],stderr=subprocess.DEVNULL,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                clip=np.frombuffer(raw,dtype='<f4').reshape(-1,2)*max(0,min(1,volume))
                with self.lock:
                    if token==self.generation and self.active:self.clip=clip; self.offset=0
            except Exception: pass
        threading.Thread(target=decode,daemon=True).start()
    def devices(self,name):
        return sc.all_microphones(include_loopback=False) if name=='mic' else sc.all_speakers()
    def open(self,stack,mic,desktop):
        readers={}
        for f in self.filters.values():f.reset()
        for name,enabled in [('mic',mic),('desktop',desktop)]:
            if not enabled: continue
            ident=self.settings[name]['device']
            dev=next((d for d in self.devices(name) if str(d.id)==ident),None) if ident else (sc.default_microphone() if name=='mic' else sc.default_speaker())
            if dev is None: raise RuntimeError('Selected '+name+' device unavailable')
            if name=='desktop': dev=sc.get_microphone(dev.id,include_loopback=True)
            readers[name]=stack.enter_context(dev.recorder(samplerate=48000,channels=2,blocksize=960))
        self.active=True
        stack.callback(self.end_session)
        return readers
    def mix(self,readers):
        mixed=np.zeros((960,2),dtype=np.float32)
        for name in ('mic','desktop'):
            if name not in readers: self.levels[name]=0.; continue
            x=self.filters[name].process(readers[name].record(numframes=960),self.settings[name].copy())
            self.levels[name]=float(np.max(np.abs(x))); mixed+=x
        x=np.zeros((960,2),dtype=np.float32)
        with self.lock:
            if self.clip is not None:
                chunk=self.clip[self.offset:self.offset+960]; x[:len(chunk)]=chunk; self.offset+=len(chunk)
                if self.offset>=len(self.clip):self.clip=None
        x=self.filters['alerts'].process(x,self.settings['alerts'].copy())
        self.levels['alerts']=float(np.max(np.abs(x))); mixed+=x
        return np.clip(mixed,-1,1)
    def end_session(self):
        self.active=False; self.stop_alert()
    def reset(self):
        for name in self.levels: self.levels[name]=0.
