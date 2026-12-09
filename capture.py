import threading, queue, time
from scenes import Composer
from native_capture import NativeCapture
from window_capture import grab
from transitions import blend
import cv2
import mss
import numpy as np

class Capture:
    def __init__(self):
        self.frames=queue.Queue(1); self.preview_frames=queue.Queue(1); self.preview_composer=Composer(); self.studio_mode=False; self.take_request=None; self.transition=None; self.last_program=None; self.errors=queue.Queue(); self.stop=threading.Event(); self.thread=None
        self.render_fps=0.; self.render_ms=0.; self.alerts=None; self.composer=Composer(); self.on_frame=None; self.lock=threading.Lock(); self.writer=None; self.overlay=(.72,.72,.25)
    def start(self, kind, index, width, height, fps, webcam=0):
        if self.thread and self.thread.is_alive(): raise RuntimeError('Stop the current capture first')
        self.stop.clear(); self.thread=threading.Thread(target=self.run,args=(kind,index,width,height,fps,webcam),daemon=True); self.thread.start()
    def run(self,kind,index,w,h,fps,webcam):
        cam=None; screen=None; native=None
        try:
            if kind in ('Webcam','Display + Webcam'):
                cam=cv2.VideoCapture(webcam if kind=='Display + Webcam' else index,cv2.CAP_DSHOW)
                if not cam.isOpened(): raise RuntimeError('Cannot open webcam')
            if kind not in ('Webcam','Window / Game'):
                screen=mss.mss()
                if not 1<=index<len(screen.monitors): raise RuntimeError('Monitor index unavailable')
                try: native=NativeCapture(screen.monitors[index])
                except (OSError,RuntimeError): pass
            blank=np.zeros((h,w,3),dtype=np.uint8)
            deadline=time.monotonic(); sample_start=deadline; count=0; self.render_fps=0.; self.render_ms=0.
            while not self.stop.is_set():
                frame_start=time.monotonic()
                needs_capture=any(i.get('visible') and i.get('kind')=='Capture' for i in self.composer.items) or (self.studio_mode and any(i.get('visible') and i.get('kind')=='Capture' for i in self.preview_composer.items)) or self.take_request is not None
                if not needs_capture:
                    frame=blank
                elif kind=='Webcam':
                    ok,frame=cam.read()
                    if not ok: raise RuntimeError('Webcam frame unavailable')
                elif kind=='Window / Game':
                    frame=grab(index)
                    if frame is None: frame=np.zeros((h,w,3),dtype=np.uint8)
                else:
                    frame=None
                    if native is not None:
                        try: frame=native.read()
                        except RuntimeError: native.close(); native=None
                    if frame is None: frame=cv2.cvtColor(np.array(screen.grab(screen.monitors[index])),cv2.COLOR_BGRA2BGR)
                if frame.shape[:2]!=(h,w): frame=cv2.resize(frame,(w,h))
                if needs_capture and kind=='Display + Webcam':
                    ok, inset=cam.read()
                    if not ok: raise RuntimeError('Webcam frame unavailable')
                    x,y,scale=self.overlay; iw=max(2,int(w*scale)); ih=min(h,max(2,int(iw*inset.shape[0]/inset.shape[1]))); px=min(w-iw,max(0,int(x*w))); py=min(h-ih,max(0,int(y*h))); frame[py:py+ih,px:px+iw]=cv2.resize(inset,(iw,ih))
                base=frame
                request=self.take_request
                if request is not None:
                    self.take_request=None
                    items,kind_t,duration=request
                    self.composer.set(items)
                    self.transition=(self.last_program.copy(),time.monotonic(),kind_t,duration) if self.last_program is not None and kind_t!='Cut' else None
                frame=self.composer.render(base)
                if self.transition:
                    old,start,kind_t,duration=self.transition
                    progress=(time.monotonic()-start)/duration
                    frame=blend(old,frame,progress,kind_t)
                    if progress>=1:self.transition=None
                self.last_program=frame.copy()
                if self.studio_mode:
                    draft=self.preview_composer.render(base)
                    try:self.preview_frames.get_nowait()
                    except queue.Empty:pass
                    self.preview_frames.put_nowait(draft)
                if self.alerts: frame=self.alerts.render(frame)
                if self.on_frame: self.on_frame(frame)
                with self.lock:
                    if self.writer is not None: self.writer.write(frame)
                try: self.frames.get_nowait()
                except queue.Empty: pass
                self.frames.put_nowait(frame)
                now=time.monotonic(); self.render_ms=(now-frame_start)*1000; count+=1
                if now-sample_start>=1: self.render_fps=count/(now-sample_start); count=0; sample_start=now
                deadline=max(deadline+1/fps,time.monotonic()); self.stop.wait(max(0,deadline-time.monotonic()))
        except Exception as e: self.errors.put(str(e))
        finally:
            self.end_record()
            self.composer.close(); self.preview_composer.close(); self.transition=None; self.last_program=None; self.take_request=None
            if cam is not None: cam.release()
            if native is not None: native.close()
            if screen is not None: screen.close()
    def record(self,path,w,h,fps):
        with self.lock:
            if not self.thread or not self.thread.is_alive() or self.stop.is_set(): raise RuntimeError('Start capture first')
            if self.writer is not None: raise RuntimeError('Already recording')
            writer=cv2.VideoWriter(path,cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
            if not writer.isOpened(): writer.release(); raise RuntimeError('Cannot open recording file')
            self.writer=writer
    def end_record(self):
        with self.lock:
            if self.writer is not None: self.writer.release(); self.writer=None
    def close(self):
        self.stop.set(); self.end_record()
