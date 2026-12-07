import time, threading, collections
from tkinter import ttk, StringVar, BooleanVar, DoubleVar, messagebox
import cv2

class Alerts:
    def __init__(self, app, parent):
        self.app=app; self.lock=threading.Lock(); self.pending=collections.deque(maxlen=30); self.current=None
        self.cfg=app.cfg.setdefault('alerts',{'enabled':True,'duration':5,'position':'Top','accent':'#9146ff'})
        self.enabled=BooleanVar(value=self.cfg['enabled']); self.duration=DoubleVar(value=self.cfg['duration']); self.position=StringVar(value=self.cfg['position']); self.accent=StringVar(value=self.cfg['accent'])
        ttk.Label(parent,text='Stream alerts',style='Brand.TLabel').pack(anchor='w'); ttk.Label(parent,text='Customize notifications rendered into your broadcast and recording.').pack(anchor='w',pady=(0,18))
        panel=ttk.Labelframe(parent,text='Overlay appearance',padding=16); panel.pack(fill='x')
        ttk.Checkbutton(panel,text='Enable alerts',variable=self.enabled).pack(anchor='w'); ttk.Label(panel,text='Duration (seconds)').pack(anchor='w'); ttk.Spinbox(panel,from_=1,to=20,textvariable=self.duration,width=8).pack(anchor='w'); ttk.Label(panel,text='Position').pack(anchor='w'); ttk.Combobox(panel,textvariable=self.position,values=['Top','Center','Bottom'],state='readonly').pack(anchor='w'); ttk.Label(panel,text='Accent color (#RRGGBB)').pack(anchor='w'); ttk.Entry(panel,textvariable=self.accent).pack(anchor='w'); ttk.Button(panel,text='Save appearance',command=self.save,style='Accent.TButton').pack(anchor='w',pady=10)
        tests=ttk.Labelframe(parent,text='Test notifications',padding=16); tests.pack(fill='x',pady=16)
        for kind in ['Follow','Subscription','Gift subscription','Raid','Bits']:
            ttk.Button(tests,text=kind,command=lambda k=kind:self.push(k,'SampleViewer')).pack(side='left',padx=4)
        ttk.Label(parent,text='Live IRC alerts: subscriptions, gifts, raids and Bits. Follows are test-only until EventSub is integrated. Start studio preview to see alerts.').pack(anchor='w')
    def save(self):
        try:
            color=self.accent.get(); assert len(color)==7 and color.startswith('#'); int(color[1:],16); duration=float(self.duration.get()); assert 1<=duration<=20
        except Exception: return messagebox.showerror('Alerts','Enter a valid hex color and duration from 1 to 20 seconds.')
        with self.lock:
            self.cfg.update(enabled=self.enabled.get(),duration=duration,position=self.position.get(),accent=color)
            if not self.cfg['enabled']: self.pending.clear(); self.current=None
        self.app.save()
    def push(self,kind,user):
        with self.lock:
            if self.cfg['enabled']: self.pending.append((kind,str(user)[:60]))
    def notice(self,line):
        tags=dict(x.split('=',1) for x in line.split(' ',1)[0].lstrip('@').split(';') if '=' in x)
        kind={'sub':'Subscription','resub':'Subscription','subgift':'Gift subscription','anonsubgift':'Gift subscription','raid':'Raid'}.get(tags.get('msg-id'))
        if kind: self.push(kind,tags.get('display-name') or tags.get('login') or 'Viewer')
    def render(self,frame):
        with self.lock:
            if not self.cfg['enabled']: return frame
            now=time.monotonic()
            if self.current and now>=self.current[2]: self.current=None
            if not self.current and self.pending:
                kind,user=self.pending.popleft(); self.current=(kind,user,now+self.cfg['duration'])
            current=self.current; cfg=dict(self.cfg)
        if not current: return frame
        h,w=frame.shape[:2]; bw=int(w*.65); bh=int(h*.15); x=(w-bw)//2; y={'Top':int(h*.05),'Center':(h-bh)//2,'Bottom':int(h*.8)}.get(cfg['position'],int(h*.05)); color=tuple(int(cfg['accent'][i:i+2],16) for i in (5,3,1)); cv2.rectangle(frame,(x,y),(x+bw,y+bh),(25,22,30),-1); cv2.rectangle(frame,(x,y),(x+bw,y+max(3,h//150)),color,-1)
        for text,offset,scale in [(current[0].upper(),.40,.65),(current[1],.78,.9)]:
            text=text.encode('ascii','replace').decode(); s=max(.3,w/1280*scale); tw=cv2.getTextSize(text,cv2.FONT_HERSHEY_SIMPLEX,s,2)[0][0]; s*=min(1,(bw-12)/max(1,tw)); tw=cv2.getTextSize(text,cv2.FONT_HERSHEY_SIMPLEX,s,2)[0][0]; cv2.putText(frame,text,(x+(bw-tw)//2,y+int(bh*offset)),cv2.FONT_HERSHEY_SIMPLEX,s,(245,245,245),2,cv2.LINE_AA)
        return frame
