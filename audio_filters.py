"""Stateful 48 kHz stereo filters, shared by streaming and recording."""
import numpy as np

class AudioFilters:
    def __init__(self):
        self.reset()
    def reset(self):
        self.envelope=1.; self.gate=1.; self.noise=0.001; self.delay=None; self.delay_ms=-1; self.clipped=False
    def process(self, samples, cfg):
        x=np.nan_to_num(np.asarray(samples,dtype=np.float32),nan=0.,posinf=0.,neginf=0.)
        x=x*float(cfg.get('gain',1))*10**(float(cfg.get('gain_db',0))/20)
        peak=float(np.max(np.abs(x))) if x.size else 0.
        self.clipped=peak>=1.
        rms=float(np.sqrt(np.mean(x*x))) if x.size else 0.
        # Conservative adaptive broadband attenuation, not speech isolation.
        strength=float(cfg.get('noise_reduction',0))/100
        if rms < self.noise*3 or rms < .015:
            self.noise=.98*self.noise+.02*rms
        if strength:
            x*=max(1-strength,1-strength*min(1,self.noise*2/max(rms,1e-8)))
        threshold=float(cfg.get('gate',0))
        target=0. if threshold and peak<threshold else 1.
        end=self.gate+(target-self.gate)*(.9 if target else .25)
        x*=np.linspace(self.gate,end,len(x),dtype=np.float32)[:,None]; self.gate=end
        if cfg.get('compress',False):
            threshold=10**(float(cfg.get('compress_db',-12))/20)
            ratio=max(1,float(cfg.get('ratio',4)))
            target=min(1.,(threshold+(peak-threshold)/ratio)/max(peak,1e-8)) if peak>threshold else 1.
            end=self.envelope+(target-self.envelope)*(.9 if target<self.envelope else .15)
            x*=np.linspace(self.envelope,end,len(x),dtype=np.float32)[:,None]; self.envelope=end
        else:self.envelope=1.
        limit=max(0.,min(1.,float(cfg.get('limit',.95))))
        x=np.clip(x,-limit,limit)
        ms=max(0,min(2000,int(cfg.get('delay_ms',0))))
        if ms!=self.delay_ms:
            self.delay=np.zeros((ms*48,x.shape[1]),dtype=np.float32); self.delay_ms=ms
        if ms:
            combined=np.concatenate((self.delay,x)); x=combined[:len(x)]; self.delay=combined[len(x):]
        if cfg.get('mute'):x=np.zeros_like(x)
        return x
