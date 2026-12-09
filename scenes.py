import cv2
import mss
from window_capture import grab, windows
from source_filters import apply, DEFAULTS
import numpy as np
from PIL import Image, ImageDraw, ImageFont

def source(name,kind,value=''):
    return dict(name=name,kind=kind,value=value,x=0.,y=0.,w=1.,h=1.,visible=True,locked=False)

class Composer:
    def __init__(self): self.items=(); self.media={}; self.browser_frames={}; self.static_key=None; self.static_frame=None
    def set(self,items): self.items=tuple(dict(i) for i in items)
    def close(self):
        for v in self.media.values():
            if hasattr(v,'release'): v.release()
            elif hasattr(v,'close'): v.close()
        self.media.clear(); self.static_key=None; self.static_frame=None
    def render(self,base):
        h,w=base.shape[:2]; items=self.items
        static=all(not i.get('visible') or i.get('kind') in ('Text','Image','Color Source') for i in items)
        cache_key=(h,w,items) if static else None
        if static and self.static_key==cache_key and self.static_frame is not None: return self.static_frame.copy()
        out=np.zeros_like(base); used=set()
        for i in items:
            if not i['visible']: continue
            x,y=int(i['x']*w),int(i['y']*h); sw,sh=max(1,int(i['w']*w)),max(1,int(i['h']*h)); kind=i['kind']; val=i['value']; key=(kind,val)
            if kind=='Capture': img=base
            elif kind in ('Display Capture','Window Capture','Video Capture Device'):
                try:
                    if kind=='Display Capture':
                        capture_key=('monitor_session','')
                        used.add(capture_key)
                        if capture_key not in self.media:self.media[capture_key]=mss.mss()
                        screen=self.media[capture_key]
                        idx=int(val)
                        if not 1<=idx<len(screen.monitors):continue
                        img=cv2.cvtColor(np.array(screen.grab(screen.monitors[idx])),cv2.COLOR_BGRA2BGR)
                    elif kind=='Window Capture':
                        matches=[hwnd for hwnd,title in windows() if title==val]
                        if len(matches)!=1:continue
                        img=grab(matches[0])
                    else:
                        used.add(key)
                        if key not in self.media:self.media[key]=cv2.VideoCapture(int(val),cv2.CAP_DSHOW)
                        ok,img=self.media[key].read()
                        if not ok:continue
                    if img is None:continue
                except Exception:continue
            elif kind=='Color Source':
                img=np.full((sh,sw,3),tuple(bytes.fromhex(val.lstrip('#')))[::-1],dtype=np.uint8)
            elif kind=='Browser':
                img=self.browser_frames.get(val)
                if img is None: continue
            elif kind=='Text':
                p=Image.new('RGBA',(sw,sh)); d=ImageDraw.Draw(p)
                try: font=ImageFont.truetype('arial.ttf',max(12,sh//3))
                except OSError: font=ImageFont.load_default()
                d.text((4,4),val,font=font,fill='white',stroke_width=1,stroke_fill='black'); img=cv2.cvtColor(np.array(p),cv2.COLOR_RGBA2BGRA)
            elif kind in ('Image','Video'):
                used.add(key)
                if key not in self.media:
                    self.media[key]=cv2.imread(val,cv2.IMREAD_UNCHANGED) if kind=='Image' else cv2.VideoCapture(val)
                img=self.media[key]
                if kind=='Video':
                    ok,frame=img.read()
                    if not ok: img.set(cv2.CAP_PROP_POS_FRAMES,0); ok,frame=img.read()
                    img=frame if ok else None
                if img is None: continue
            else: continue
            img=apply(img,i,sw,sh) if any(i.get(k,v)!=v for k,v in DEFAULTS.items()) else cv2.resize(img,(sw,sh)); x=max(0,min(w-1,x)); y=max(0,min(h-1,y)); img=img[:h-y,:w-x]; dest=out[y:y+img.shape[0],x:x+img.shape[1]]
            if img.ndim==2: img=cv2.cvtColor(img,cv2.COLOR_GRAY2BGR)
            if img.shape[2]==4:
                a=img[:,:,3:4].astype(float)/255; dest[:]=(img[:,:,:3]*a+dest*(1-a)).astype(np.uint8)
            else: dest[:]=img[:,:,:3]
        for key in list(self.media):
            if key not in used:
                v=self.media.pop(key)
                if hasattr(v,'release'): v.release()
                elif hasattr(v,'close'): v.close()
        self.static_key=cache_key; self.static_frame=out.copy() if static else None
        return out
