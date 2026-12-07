import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import ctypes, os, json
from capture import Capture
from scenes import source
from live import Live
import keyring
import time
from audio import Audio, mux
from mixer import Mixer
import tempfile, threading, shutil
from PIL import Image, ImageTk
import cv2, queue
from tkinter import filedialog
from pathlib import Path

class Studio:
 def __init__(self, app, parent):
  self.app=app; self.parent=parent; self.engine=None; self.capture=Capture(); self.photo=None; self.active=False; self.recording=False; self.audio=Audio(); self.finalizing=False
  self.live=Live(); self.capture.on_frame=self.live.offer
  self.data=app.cfg.setdefault('studio',{'scenes':{'Gameplay':[], 'Starting Soon':[]},'selected':'Gameplay','layout':{}})
  self.mixer=Mixer(self.data.setdefault('mixer',{})); self.mixer_window=None
  for name,items in self.data['scenes'].items():
   if not items or any(isinstance(i,str) for i in items): self.data['scenes'][name]=[source('Live capture','Capture')]
  self.toolbar=ttk.Frame(parent,style='Panel.TFrame',padding=(8,6)); self.toolbar.pack(side='bottom',fill='x',pady=(6,0))
  self.status=ttk.Label(self.toolbar,text='Capture offline',style='Panel.TLabel',wraplength=240); self.status.pack(side='left',fill='x',expand=True)
  for label,fn,style in [('Go live',self.stream_dialog,'Accent.TButton'),('Stop stream',self.live.close,'TButton'),('Record / stop',self.toggle_record,'TButton'),('Preview / stop',self.toggle_capture,'TButton'),('Settings',self.open_settings,'TButton')]:
   ttk.Button(self.toolbar,text=label,command=fn,style=style).pack(side='right',padx=3)
  self.kind=tk.StringVar(value='Display'); self.index=tk.StringVar(value='1'); self.res=tk.StringVar(value='1280x720'); self.fps=tk.StringVar(value='30'); self.webcam=tk.StringVar(value='0'); self.mic=tk.BooleanVar(value=True); self.desktop=tk.BooleanVar(value=False)
  self.outer=ttk.Panedwindow(parent,orient='vertical'); self.outer.pack(fill='both',expand=True)
  self.top=ttk.Panedwindow(self.outer,orient='horizontal'); self.bottom=ttk.Panedwindow(self.outer,orient='horizontal'); self.outer.add(self.top,weight=4); self.outer.add(self.bottom,weight=1)
  preview=ttk.Labelframe(self.top,text='PROGRAM'); self.top.add(preview,weight=3)
  self.canvas=tk.Canvas(preview,bg='#090b10',highlightthickness=0,width=480,height=240); self.canvas.pack(fill='both',expand=True); self.canvas.bind('<Configure>',self.draw); self.canvas.bind('<B1-Motion>',self.move_source); self.canvas.bind('<ButtonRelease-1>',lambda e:self.app.save())
  activity=ttk.Labelframe(self.top,text='LIVE CHAT'); self.top.add(activity,weight=1)
  row=ttk.Frame(activity); row.pack(side='bottom',fill='x'); self.message=ttk.Entry(row,width=12); self.message.pack(side='left',fill='x',expand=True); ttk.Button(row,text='Send',command=self.send).pack(side='right'); self.message.bind('<Return>',lambda e:self.send())
  self.chat=tk.Text(activity,state='disabled',wrap='word',width=22,height=5); self.chat.pack(fill='both',expand=True)
  for label in ('Scenes','Sources','Audio mixer'):
   frame=ttk.Labelframe(self.bottom,text=label); self.bottom.add(frame,weight=2 if label=='Sources' else 1)
   if label=='Audio mixer':
    self.inline_meters={}
    for name,title in [('mic','Microphone'),('desktop','Desktop audio')]:
     r=ttk.Frame(frame); r.pack(fill='x'); ttk.Label(r,text=title).pack(side='left'); v=tk.BooleanVar(value=self.mixer.settings[name]['mute']); ttk.Checkbutton(r,text='Mute',variable=v,command=lambda n=name,v=v:self.set_mix(n,'mute',v.get())).pack(side='right'); meter=ttk.Progressbar(frame,maximum=100); meter.pack(fill='x'); self.inline_meters[name]=meter
     ttk.Scale(frame,from_=0,to=2,value=self.mixer.settings[name]['gain'],command=lambda v,n=name:self.set_mix(n,'gain',float(v))).pack(fill='x')
    ttk.Button(frame,text='Mixer settings',command=self.open_mixer).pack(fill='x'); continue
   row=ttk.Frame(frame); row.pack(side='bottom',fill='x'); ttk.Button(row,text='+ Add',command=self.add_scene if label=='Scenes' else self.add_source).pack(side='left'); ttk.Button(row,text='Remove',command=self.remove_scene if label=='Scenes' else self.remove_source).pack(side='left')
   if label=='Sources':
    tools=ttk.Frame(frame); tools.pack(side='bottom',fill='x')
    for title,fn in [('Edit',self.edit_source),('Hide',lambda:self.flag('visible')),('Lock',lambda:self.flag('locked')),('↑',lambda:self.layer(1)),('↓',lambda:self.layer(-1))]: ttk.Button(tools,text=title,command=fn,width=5).pack(side='left',expand=True,fill='x')
   box=tk.Listbox(frame,exportselection=False,height=3,width=15); box.pack(fill='both',expand=True); setattr(self,label.lower(),box)
  self.scenes.bind('<<ListboxSelect>>',self.select_scene); self.refresh(); parent.after(400,self.restore_layout); parent.after(40,self.tick)
 def set_mix(self,name,key,value):
  self.mixer.settings[name][key]=value; self.app.save()
 def open_settings(self):
  if hasattr(self,'settings_window') and self.settings_window.winfo_exists(): self.settings_window.lift(); return
  win=self.settings_window=tk.Toplevel(self.parent); win.title('Studio settings'); win.resizable(True,True)
  frame=ttk.Frame(win,padding=16); frame.pack(fill='both',expand=True)
  for label,var,values in [('Capture',self.kind,['Display','Webcam','Display + Webcam']),('Device index',self.index,['0','1','2','3']),('Resolution',self.res,['1280x720','1920x1080','854x480']),('FPS',self.fps,['15','30','60']),('Inset camera',self.webcam,['0','1','2','3'])]:
   r=ttk.Frame(frame); r.pack(fill='x',pady=4); ttk.Label(r,text=label).pack(side='left',padx=(0,20)); ttk.Combobox(r,textvariable=var,values=values,state='readonly',width=20).pack(side='right')
  ttk.Checkbutton(frame,text='Microphone',variable=self.mic).pack(anchor='w'); ttk.Checkbutton(frame,text='Desktop audio',variable=self.desktop).pack(anchor='w'); ttk.Label(frame,text='Webcam size').pack(anchor='w'); ttk.Scale(frame,from_=.1,to=.5,value=self.capture.overlay[2],command=self.resize_overlay).pack(fill='x'); ttk.Button(frame,text='Save workspace layout',command=self.save_layout).pack(fill='x'); ttk.Button(frame,text='Close',command=win.destroy).pack(fill='x')
 def open_mixer(self):
  if self.mixer_window and self.mixer_window.winfo_exists(): self.mixer_window.lift(); return
  win=tk.Toplevel(self.parent); self.mixer_window=win; win.title('Advanced audio mixer'); self.mix_meters={}
  ttk.Label(win,text='Meters active during recording or streaming. Device changes apply on next start.').pack(padx=12,pady=8)
  def change(name,key,value):
   self.mixer.settings[name][key]=value; self.app.save()
  for name,title in [('mic','Microphone'),('desktop','Desktop audio')]:
   f=ttk.Labelframe(win,text=title); f.pack(fill='x',padx=12,pady=6); cfg=self.mixer.settings[name]
   try: devices=self.mixer.devices(name)
   except Exception as e: devices=[]; ttk.Label(f,text=str(e)).pack()
   labels={'Default device':''}; labels.update({f'{d.name} [{i+1}]':str(d.id) for i,d in enumerate(devices)})
   current=next((k for k,v in labels.items() if v==cfg['device']), 'Unavailable saved device')
   combo=ttk.Combobox(f,values=list(labels),state='readonly',width=55); combo.set(current); combo.pack(fill='x'); combo.bind('<<ComboboxSelected>>',lambda e,n=name,c=combo,l=labels:change(n,'device',l[c.get()]))
   meter=ttk.Progressbar(f,maximum=100); meter.pack(fill='x',pady=4); self.mix_meters[name]=meter
   for key,label,lo,hi in [('gain','Volume',0,2),('gate','Noise gate threshold',0,.2),('limit','Peak ceiling',.1,1)]:
    ttk.Label(f,text=label).pack(anchor='w'); ttk.Scale(f,from_=lo,to=hi,value=cfg[key],command=lambda v,n=name,k=key:change(n,k,float(v))).pack(fill='x')
   for key,label in [('mute','Mute'),('compress','4:1 compressor')]:
    var=tk.BooleanVar(win,value=cfg[key]); ttk.Checkbutton(f,text=label,variable=var,command=lambda n=name,k=key,v=var:change(n,k,v.get())).pack(anchor='w')
  ttk.Button(win,text='Close',command=win.destroy).pack(pady=8)
 def draw(self,event=None):
  if self.active: return
  c=self.canvas; c.delete('all'); w=c.winfo_width(); h=c.winfo_height(); c.create_text(w/2,h/2,text='PREVIEW OFFLINE\n'+self.data['selected']+'\nCapture engine not initialized',fill='#bdbdc7',justify='center',font=('Segoe UI',15,'bold'))
 def toggle_capture(self):
  if self.active:
   self.live.close()
   if self.recording: self.toggle_record()
   self.capture.close(); self.active=False; self.recording=False; self.status.configure(text='Capture stopped'); self.draw(); return
  try:
   w,h=map(int,self.res.get().split('x')); fps=int(self.fps.get()); self.params=(w,h,fps)
   self.capture.start(self.kind.get(),int(self.index.get()),w,h,fps,int(self.webcam.get())); self.active=True; self.status.configure(text='Starting capture…')
  except Exception as e: messagebox.showerror('Capture',str(e))
 def toggle_record(self):
  if self.recording:
   self.capture.end_record(); self.recording=False
   if self.audio_path:
    self.finalizing=True; self.status.configure(text='Finalizing recording…'); threading.Thread(target=self.finish_audio,daemon=False).start()
   else: self.status.configure(text='Recording saved')
   return
  if self.finalizing: return
  if self.live.thread and self.live.thread.is_alive(): messagebox.showinfo("Recording","Stop streaming before recording in this version"); return
  if not self.active: messagebox.showinfo('Recording','Start preview first'); return
  path=filedialog.asksaveasfilename(defaultextension='.mp4',filetypes=[('MP4 video','*.mp4')])
  if not path:return
  try:
   self.audio_path=None; self.target=path
   if self.mic.get() or self.desktop.get():
    self.temp=tempfile.mkdtemp(prefix='disasterstudio-'); self.audio_path=os.path.join(self.temp,'audio.wav'); self.video_path=os.path.join(self.temp,'video.mp4')
    self.capture.record(self.video_path,*self.params); self.audio.start(self.audio_path,self.mic.get(),self.desktop.get(),self.mixer)
   else: self.capture.record(path,*self.params)
   self.recording=True; self.status.configure(text='Recording')
  except Exception as e: messagebox.showerror('Recording',str(e))
 def finish_audio(self):
  try:
   self.audio.close()
   if self.audio.error: raise RuntimeError(self.audio.error)
   mux(self.video_path,self.audio_path,self.target); shutil.rmtree(self.temp); self.result='Recording saved'
  except Exception as e: self.result=f'Audio finalization failed: {e}. Raw files: {self.temp}'
 def stream_dialog(self):
  if hasattr(self,'stream_window') and self.stream_window.winfo_exists(): self.stream_window.lift(); return
  win=self.stream_window=tk.Toplevel(self.parent); win.title('Live streaming'); win.geometry('470x370')
  settings=self.data.setdefault('stream',{}); platform=tk.StringVar(value=settings.get('platform','Twitch')); endpoint=tk.StringVar(value=settings.get('endpoint','')); encoder=tk.StringVar(value=settings.get('encoder','libx264')); bitrate=tk.StringVar(value=str(settings.get('bitrate',4500))); key=tk.StringVar(); remember=tk.BooleanVar(value=False)
  destinations={'Twitch':'rtmps://live.twitch.tv:443/app','YouTube':'rtmps://a.rtmps.youtube.com/live2','Kick':'','Custom':''}
  for label,var,choices in [('Platform',platform,list(destinations)),('Server override (required for Kick/Custom)',endpoint,None),('Stream key',key,None),('Encoder',encoder,['libx264','h264_nvenc','h264_amf','h264_qsv']),('Video bitrate (kbps)',bitrate,None)]:
   ttk.Label(win,text=label).pack(anchor='w',padx=10); widget=ttk.Combobox(win,textvariable=var,values=choices,state='readonly') if choices else ttk.Entry(win,textvariable=var,show='*' if var is key else ''); widget.pack(fill='x',padx=10)
  def load_key():
   try: key.set(keyring.get_password('DisasterStudioStream',platform.get()) or '')
   except Exception: messagebox.showerror('Credentials','Credential Manager unavailable',parent=win)
  def forget():
   try: keyring.delete_password('DisasterStudioStream',platform.get())
   except keyring.errors.PasswordDeleteError: pass
   except Exception: messagebox.showerror('Credentials','Could not remove saved key',parent=win); return
   key.set('')
  ttk.Checkbutton(win,text='Save key in Windows Credential Manager',variable=remember).pack(anchor='w'); ttk.Button(win,text='Load saved key',command=load_key).pack(side='left',anchor='s'); ttk.Button(win,text='Forget key',command=forget).pack(side='left',anchor='s')
  def start():
   try:
    if not self.active or not self.capture.thread.is_alive(): raise ValueError('Start preview first')
    if self.recording or self.finalizing: raise ValueError('Stop recording first')
    server=endpoint.get().strip() or destinations[platform.get()]; secret=key.get().strip(); rate=int(bitrate.get())
    if not server.startswith(('rtmp://','rtmps://')) or not secret or any(c.isspace() for c in server+secret) or not 500<=rate<=50000: raise ValueError('Enter valid RTMP server, key and bitrate (500–50000)')
    if not messagebox.askyesno('Go live','Broadcast the current preview and selected audio devices?',parent=win): return
    if remember.get(): keyring.set_password('DisasterStudioStream',platform.get(),secret)
    settings.update(platform=platform.get(),endpoint=endpoint.get().strip(),encoder=encoder.get(),bitrate=rate); self.app.save()
    self.live.start(self.params,server.rstrip('/')+'/'+secret,encoder.get(),rate,self.mic.get(),self.desktop.get(),self.mixer)
   except Exception as e: messagebox.showerror('Streaming',str(e),parent=win)
  ttk.Button(win,text='Start streaming',command=start).pack(fill='x'); ttk.Button(win,text='Stop streaming',command=self.live.close).pack(fill='x'); self.stream_status=ttk.Label(win,text=self.live.state); self.stream_status.pack(anchor='w')
 def resize_overlay(self,v):
  x,y,_=self.capture.overlay; self.capture.overlay=(x,y,float(v))
 def move_overlay(self,e):
  if not self.active or not self.photo:return
  w,h=self.photo.width(),self.photo.height(); x=(e.x-(self.canvas.winfo_width()-w)/2)/w; y=(e.y-(self.canvas.winfo_height()-h)/2)/h; self.capture.overlay=(x,y,self.capture.overlay[2])
 def tick(self):
  for name,meter in self.inline_meters.items(): meter['value']=100*self.mixer.levels[name]
  if self.mixer_window and self.mixer_window.winfo_exists():
   for name,meter in self.mix_meters.items(): meter['value']=100*self.mixer.levels[name]
  if hasattr(self,"stream_status") and self.stream_status.winfo_exists():
   elapsed=int(time.monotonic()-self.live.started) if self.live.started else 0
   self.stream_status.configure(text=f"{self.live.state} | {elapsed//60:02}:{elapsed%60:02} | Queue drops: {self.live.dropped}")
  if hasattr(self,'result'):
   self.status.configure(text=self.result); del self.result; self.finalizing=False
  try:
   error=self.capture.errors.get_nowait(); self.live.close();
   if self.recording: self.toggle_record()
   self.active=False; self.recording=False; self.status.configure(text=error); self.draw()
  except queue.Empty: pass
  try:
   frame=self.capture.frames.get_nowait()
   if self.active:
    img=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)); img.thumbnail((max(1,self.canvas.winfo_width()),max(1,self.canvas.winfo_height()))); self.photo=ImageTk.PhotoImage(img); self.canvas.delete('all'); self.canvas.create_image(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,image=self.photo); 
    if self.recording: self.status.configure(text='Recording' + (' — audio error: '+self.audio.error if self.audio.error else ''))
  except queue.Empty: pass
  self.parent.after(40,self.tick)
 def refresh(self):
  self.scenes.delete(0,'end'); names=list(self.data['scenes']); self.scenes.insert('end',*names); self.scenes.selection_set(names.index(self.data['selected'])); self.sources.delete(0,'end'); self.update_sources(); self.draw(); self.app.save()
 def select_scene(self,event=None):
  if self.scenes.curselection():
   self.data['selected']=self.scenes.get(self.scenes.curselection()[0]); self.sources.delete(0,'end'); self.update_sources(); self.draw(); self.app.save()
 def add_scene(self):
  name=simpledialog.askstring('Scene','Scene name',parent=self.parent)
  if name and name.strip() and name.strip() not in self.data['scenes']: self.data['scenes'][name.strip()]=[source('Live capture','Capture')]; self.data['selected']=name.strip(); self.refresh()
 def remove_scene(self):
  if len(self.data['scenes'])>1 and messagebox.askyesno('Remove scene','Remove selected scene and its source definitions?'):
   del self.data['scenes'][self.data['selected']]; self.data['selected']=next(iter(self.data['scenes'])); self.refresh()
 def items(self): return self.data['scenes'][self.data['selected']]
 def update_sources(self,idx=None):
  self.sources.delete(0,'end'); self.sources.insert('end',*[i['name']+(' [hidden]' if not i['visible'] else '')+(' [locked]' if i['locked'] else '') for i in self.items()]); self.capture.composer.set(self.items())
  if idx is not None and 0<=idx<len(self.items()): self.sources.selection_set(idx)
 def add_source(self):
  kind=simpledialog.askstring('Source','Type: Capture, Image, Video, or Text',parent=self.parent)
  if not kind:return
  kind=kind.strip().title()
  if kind not in ('Capture','Image','Video','Text'): return
  val=filedialog.askopenfilename() if kind in ('Image','Video') else simpledialog.askstring('Text','Overlay text') if kind=='Text' else ''
  if kind!='Capture' and not val:return
  item=source(kind,kind,val)
  if kind!='Capture': item.update(x=.1,y=.1,w=.4,h=.25)
  self.items().append(item); self.update_sources(len(self.items())-1); self.app.save()
 def chosen(self):
  sel=self.sources.curselection(); return sel[0] if sel else None
 def flag(self,key):
  n=self.chosen()
  if n is not None: self.items()[n][key]=not self.items()[n][key]; self.update_sources(n); self.app.save()
 def layer(self,delta):
  n=self.chosen()
  if n is not None and 0<=n+delta<len(self.items()):
   items=self.items(); items[n],items[n+delta]=items[n+delta],items[n]; self.update_sources(n+delta); self.app.save()
 def edit_source(self):
  n=self.chosen()
  if n is None:return
  i=self.items()[n]
  if i['locked']:return
  name=simpledialog.askstring('Source','Name',initialvalue=i['name'])
  if not name:return
  size=simpledialog.askstring('Transform','X, Y, width, height (fractions 0–1)',initialvalue=','.join(str(i[k]) for k in ('x','y','w','h')))
  if not size:return
  try:
   x,y,w,h=map(float,size.split(',')); assert 0<=x<1 and 0<=y<1 and 0<w<=1-x and 0<h<=1-y
  except Exception: messagebox.showerror('Transform','Invalid bounds'); return
  i.update(name=name,x=x,y=y,w=w,h=h); self.update_sources(n); self.app.save()
 def move_source(self,e):
  n=self.chosen()
  if n is None or not self.active or not self.photo:return
  i=self.items()[n]
  if i['locked']:return
  w,h=self.photo.width(),self.photo.height(); i['x']=max(0,min(1-i['w'],(e.x-(self.canvas.winfo_width()-w)/2)/w)); i['y']=max(0,min(1-i['h'],(e.y-(self.canvas.winfo_height()-h)/2)/h)); self.capture.composer.set(self.items())
 def remove_source(self):
  if self.sources.curselection(): self.data['scenes'][self.data['selected']].pop(self.sources.curselection()[0]); self.refresh()
 def log(self,s):
  self.chat.configure(state='normal'); self.chat.insert('end',s+'\n'); self.chat.see('end'); self.chat.configure(state='disabled')
 def send(self):
  if self.app.send(self.message.get()): self.message.delete(0,'end')
  else: self.log('Message not sent: offline, empty or rate limited.')
 def save_layout(self):
  self.data['layout_v11']={k:p.sashpos(0) for k,p in [('outer',self.outer),('top',self.top),('bottom',self.bottom)]}; self.data['layout_v11']['bottom2']=self.bottom.sashpos(1); self.app.save()
 def restore_layout(self):
  for k,p in [('outer',self.outer),('top',self.top),('bottom',self.bottom)]:
   if k in self.data['layout_v11']: p.sashpos(0,self.data['layout_v11'][k])
  if 'bottom2' in self.data['layout_v11']: self.bottom.sashpos(1,self.data['layout_v11']['bottom2'])
 def probe(self):
  from tkinter import filedialog
  path=filedialog.askopenfilename(title='Select compatible 64-bit obs.dll',filetypes=[('OBS library','obs.dll')])
  if not path:return
  try:
   with os.add_dll_directory(str(Path(path).parent)):
    dll=ctypes.CDLL(path); dll.obs_get_version_string.restype=ctypes.c_char_p; version=dll.obs_get_version_string().decode(); self.engine=dll
   self.status.configure(text='libobs '+version+' detected. Runtime not initialized.')
  except Exception as e: self.status.configure(text='Library probe failed: '+str(e))
