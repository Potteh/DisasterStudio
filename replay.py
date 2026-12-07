"""Bounded, video-only replay buffer of composited program frames."""
import collections, threading, time, queue, os, subprocess
import cv2
import imageio_ffmpeg

class Replay:
    def __init__(self, notify):
        self.notify=notify; self.lock=threading.Lock(); self.frames=collections.deque(); self.size=0; self.active=False; self.saving=False; self.worker=None; self.generation=0
    def start(self, seconds, mib, fps):
        with self.lock:
            self.generation+=1; self.frames.clear(); self.size=0; self.seconds=seconds; self.limit=mib*1024**2; self.fps=min(30,fps); self.last=0; self.active=True; self.pending=queue.Queue(1); pending=self.pending; generation=self.generation
        self.worker=threading.Thread(target=self.run,args=(pending,generation),daemon=True); self.worker.start()
    def stop(self):
        with self.lock:self.active=False; self.generation+=1; self.frames.clear(); self.size=0
    def offer(self, frame):
        now=time.monotonic()
        with self.lock:
            if not self.active or now-self.last<1/self.fps-.001:return
            self.last=now; pending=self.pending
        try:pending.put_nowait((now,frame.copy()))
        except queue.Full:pass
    def run(self,pending,generation):
        while self.active and self.generation==generation:
            try:stamp,frame=pending.get(timeout=.2)
            except queue.Empty:continue
            ok,encoded=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,80])
            if not ok:continue
            data=encoded.tobytes()
            with self.lock:
                if not self.active or self.generation!=generation:return
                self.frames.append((stamp,data)); self.size+=len(data)
                while self.frames and (self.size>self.limit or stamp-self.frames[0][0]>self.seconds):self.size-=len(self.frames.popleft()[1])
    def status(self):
        with self.lock:return (self.frames[-1][0]-self.frames[0][0] if len(self.frames)>1 else 0,self.size/1024**2)
    def save(self,path):
        with self.lock:
            if self.saving or len(self.frames)<2:raise RuntimeError('Replay is busy or needs more footage')
            frames=list(self.frames); fps=self.fps; self.saving=True
        threading.Thread(target=self.export,args=(frames,fps,path),daemon=False).start()
    def export(self,frames,fps,path):
        tmp=path+'.partial.mp4'; p=None
        try:
            cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate',str(fps),'-vcodec','mjpeg','-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',tmp]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            start=frames[0][0]; i=0
            for n in range(int((frames[-1][0]-start)*fps)+1):
                while i+1<len(frames) and frames[i+1][0]<=start+n/fps:i+=1
                p.stdin.write(frames[i][1])
            p.stdin.close()
            if p.wait(timeout=120):raise RuntimeError('FFmpeg replay export failed')
            os.replace(tmp,path); self.notify('Replay saved: '+path)
        except Exception as e:
            if p and p.poll() is None:p.kill(); p.wait()
            if os.path.exists(tmp):os.remove(tmp)
            self.notify('Replay export failed: '+str(e))
        finally:
            with self.lock:self.saving=False
