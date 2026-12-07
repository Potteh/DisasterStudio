import threading, wave, time, subprocess, tempfile, os
import numpy as np
import soundcard as sc
import imageio_ffmpeg

class Audio:
    def __init__(self):
        self.stop=threading.Event(); self.level=0.; self.gain=1.; self.error=None; self.thread=None
    def start(self,path,mic,desktop,mixer):
        self.stop.clear(); self.error=None; self.thread=threading.Thread(target=self.run,args=(path,mic,desktop,mixer),daemon=True); self.thread.start()
    def run(self,path,mic,desktop,mixer):
        from contextlib import ExitStack
        try:
            with ExitStack() as stack:
                readers=mixer.open(stack,mic,desktop)
                out=stack.enter_context(wave.open(path,'wb')); out.setparams((2,2,48000,0,'NONE','not compressed'))
                while not self.stop.is_set():
                    mixed=mixer.mix(readers); self.level=float(np.max(np.abs(mixed))); out.writeframes((mixed*32767).astype('<i2').tobytes())
                    if not readers:self.stop.wait(.02)
        except Exception as e: self.error=str(e)
        finally: self.level=0; mixer.reset()
    def close(self):
        self.stop.set()
        if self.thread: self.thread.join(5)
        if self.thread and self.thread.is_alive(): raise RuntimeError('Audio device did not stop')

def mux(video,audio,target):
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-y','-i',video,'-i',audio,'-c:v','copy','-c:a','aac','-af','apad','-shortest',target]
    subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
