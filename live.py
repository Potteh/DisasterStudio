import subprocess, threading, time, queue, socket
import numpy as np
import imageio_ffmpeg
from encoders import choose, options

class Live:
    def __init__(self):
        self.frames=queue.Queue(1); self.stop=threading.Event(); self.thread=None; self.state='Offline'; self.dropped=0; self.started=0; self.process=None; self.metrics={}; self.repeated=0; self.record_path=None
    def offer(self,frame):
        if not self.thread or not self.thread.is_alive() or self.stop.is_set(): return
        try: self.frames.put_nowait(frame)
        except queue.Full:
            self.dropped+=1
            try: self.frames.get_nowait()
            except queue.Empty: pass
            try: self.frames.put_nowait(frame)
            except queue.Full: pass
    def start(self,params,url,encoder,bitrate,mic,desktop,mixer,record_path=None,preset="Balanced",mode="CBR",keyframe=2,fallback=True):
        if self.thread and self.thread.is_alive(): raise RuntimeError('Stream already active')
        self.metrics={}; self.repeated=0; self.record_path=record_path; self.frames=queue.Queue(1); self.stop.clear(); self.dropped=0; self.started=0; self.state='Connecting'; self.thread=threading.Thread(target=self.run,args=(params,url,encoder,bitrate,mic,desktop,mixer,record_path,preset,mode,keyframe,fallback),daemon=True); self.thread.start()
    def run(self,params,url,encoder,bitrate,mic,desktop,mixer,record_path=None,preset="Balanced",mode="CBR",keyframe=2,fallback=True):
        w,h,fps=params; listener=None; audio_thread=None; p=None; audio_error=[]; progress=[]
        try:
            self.state="Testing encoder"
            encoder=choose(encoder,params,bitrate,preset,mode,keyframe,fallback)
            self.metrics["encoder"]=encoder
            if self.stop.is_set():return
            self.state="Connecting"
            listener=socket.socket(); listener.bind(('127.0.0.1',0)); listener.listen(1); listener.settimeout(0.5)
            def audio():
                from contextlib import ExitStack
                try:
                    with ExitStack() as stack:
                        conn=None
                        while not self.stop.is_set():
                            try: conn,_=listener.accept(); break
                            except socket.timeout: continue
                        if conn is None:return
                        stack.enter_context(conn); conn.settimeout(2)
                        readers=mixer.open(stack,mic,desktop)
                        while not self.stop.is_set():
                            samples=mixer.mix(readers)
                            if not readers:self.stop.wait(.02)
                            conn.sendall((samples*32767).astype('<i2').tobytes())
                except Exception:
                    if not self.stop.is_set(): audio_error.append(True); self.stop.set()
            audio_thread=threading.Thread(target=audio,daemon=True); audio_thread.start()
            cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-progress','pipe:2','-nostats','-thread_queue_size','8','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','pipe:0','-thread_queue_size','64','-f','s16le','-ar','48000','-ac','2','-i',f'tcp://127.0.0.1:{listener.getsockname()[1]}']+options(encoder,bitrate,fps,preset,mode,keyframe)
            cmd+=['-c:a','aac','-b:a','160k']
            if record_path:
                # Tee escaping is applied at both the option and slave parsing layers.
                def escape(v): return "'"+v.replace("'", "'\\''")+"'"
                cmd+=['-map','0:v','-map','1:a','-f','tee', '[f=flv:onfail=abort]'+escape(url)+'|[f=matroska:onfail=abort]'+escape(record_path)]
            else: cmd+=['-f','flv',url]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=subprocess.PIPE,stdout=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)); self.process=p
            def drain():
                for line in p.stderr:
                    key,sep,value=line.decode('utf-8','replace').strip().partition('=')
                    if sep and key in ('fps','speed','bitrate','frame','drop_frames','dup_frames'): self.metrics[key]=value
                    if line.startswith(b'out_time_us='):
                        try:
                            if int(line.split(b'=')[1])>0: progress.append(True); self.started=self.started or time.monotonic(); self.state='Streaming'
                        except ValueError: pass
            threading.Thread(target=drain,daemon=True).start()
            deadline=time.monotonic()+25
            def watchdog():
                while not self.stop.wait(.25):
                    if not self.started and time.monotonic()>deadline: self.state='Connection timed out'; self.stop.set(); p.kill(); break
            threading.Thread(target=watchdog,daemon=True).start()
            last=None; tick=time.monotonic()
            while not self.stop.is_set():
                if p.poll() is not None: raise RuntimeError('Encoder or server rejected stream; check key, destination and encoder')
                try: last=self.frames.get(timeout=.1 if last is None else 0)
                except queue.Empty:
                    if last is not None:self.repeated+=1
                if last is None: continue
                p.stdin.write(last.tobytes()); tick=max(tick+1/fps,time.monotonic()); self.stop.wait(max(0,tick-time.monotonic()))
        except Exception:
            if not self.stop.is_set(): self.state='Stream failed: check encoder, destination and key'
        finally:
            self.stop.set()
            if p:
                try: p.stdin.close(); p.wait(timeout=3)
                except Exception: p.kill(); p.wait()
            if listener: listener.close()
            if audio_thread: audio_thread.join(2)
            mixer.reset()
            self.process=None
            if audio_error: self.state='Audio capture failed'
            elif self.state in ('Streaming','Connecting','Testing encoder'): self.state='Offline'
    def close(self):
        self.stop.set()
        if self.process and self.process.poll() is None:
            # Give the writer a chance to close stdin and finalize the recording.
            p=self.process
            def unblock():
                time.sleep(4)
                if p.poll() is None:
                    try:p.kill()
                    except OSError:pass
            threading.Thread(target=unblock,daemon=True).start()
