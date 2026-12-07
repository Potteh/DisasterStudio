import auth, webbrowser
import redesign
from alerts import Alerts
from studio import Studio
import tkinter as tk
from tkinter import ttk, messagebox, colorchooser, simpledialog
import json, os, threading, queue, socket, ssl, time, re
from pathlib import Path
ROOT=Path(os.getenv('APPDATA',str(Path.home())))/'DisasterBot'; ROOT.mkdir(exist_ok=True)
FILE=ROOT/'settings.json'
DEFAULT={'channel':'','username':'','theme':'Dark','accent':'#9146ff','font':11,'commands':{'!hello':{'reply':'Hello {user}!','role':'Everyone','cooldown':10}},'timers':[], 'banned':[], 'moderation':False}
class App:
 def __init__(self):
  self.root=tk.Tk(); self.root.title('Disaster Studio v0.11'); self.root.geometry(f'{min(1280,self.root.winfo_screenwidth()-60)}x{min(760,self.root.winfo_screenheight()-100)}'); self.root.minsize(850,560)
  self.cfg=DEFAULT.copy()
  try: self.cfg.update(json.loads(FILE.read_text()))
  except (OSError,ValueError): pass
  self.events=queue.Queue(); self.sock=None; self.stop=threading.Event(); self.thread=None; self.lock=threading.Lock(); self.last={}; self.count=0; self.sent=0; self.due={}; self.connected=False
  self.auth_stop=threading.Event(); self.auth_busy=False; self.auth_client=None; self.next_check=0; self.style=ttk.Style(); self.style.theme_use('clam'); self.build(); self.apply(); self.root.after(150,self.poll); self.root.protocol('WM_DELETE_WINDOW',self.close)
 def save(self):
  tmp=FILE.with_suffix('.tmp'); tmp.write_text(json.dumps(self.cfg,indent=2)); tmp.replace(FILE)
 def build(self):
  self.header=ttk.Frame(self.root,padding=(12,5),style='Header.TFrame'); self.header.pack(fill='x'); brand=ttk.Frame(self.header,style='Header.TFrame'); brand.pack(side='left'); ttk.Label(brand,text='Disaster Studio',style='Brand.TLabel').pack(anchor='w'); ttk.Label(brand,text='CREATOR WORKSPACE  /  v0.11',style='Subtitle.TLabel').pack(anchor='w'); self.status=ttk.Label(self.header,text='Offline',style='Status.TLabel'); self.status.pack(side='right')
  self.tabs=ttk.Notebook(self.root); self.tabs.pack(fill='both',expand=True,padx=8,pady=(0,8))
  self.pages={}
  for name in ['Studio','Alerts','Dashboard','Commands','Timers','Moderation','Appearance','Connection']:
   p=ttk.Frame(self.tabs,padding=6); self.tabs.add(p,text=name); self.pages[name]=p
  self.studio=Studio(self,self.pages['Studio'])
  self.alerts=Alerts(self,self.pages['Alerts']); self.studio.capture.alerts=self.alerts
  p=self.pages['Dashboard']; self.stats=ttk.Label(p,text='Messages: 0 | Sent: 0'); self.stats.pack(anchor='w'); self.chat=tk.Text(p,state='disabled',wrap='word'); self.chat.pack(fill='both',expand=True,pady=10); row=ttk.Frame(p); row.pack(fill='x'); self.msg=ttk.Entry(row); self.msg.pack(side='left',fill='x',expand=True); self.msg.bind('<Return>',lambda e:self.manual()); ttk.Button(row,text='Send',command=self.manual).pack(side='left',padx=8)
  for name,cols in [('Commands',('Command','Reply','Permission','Cooldown')),('Timers',('Message','Seconds')),('Moderation',('Blocked phrase',))]:
   p=self.pages[name]; tree=ttk.Treeview(p,columns=cols,show='headings',selectmode='browse'); tree.pack(fill='both',expand=True); setattr(self,name.lower(),tree)
   for c in cols: tree.heading(c,text=c); tree.column(c,width=130 if c!='Reply' else 350)
   row=ttk.Frame(p); row.pack(fill='x',pady=8); ttk.Button(row,text='Add',command=lambda n=name:self.edit(n,False)).pack(side='left'); ttk.Button(row,text='Edit',command=lambda n=name:self.edit(n,True)).pack(side='left',padx=6); ttk.Button(row,text='Delete',command=lambda n=name:self.delete(n)).pack(side='left')
  self.mod=tk.BooleanVar(value=self.cfg['moderation']); ttk.Checkbutton(self.pages['Moderation'],text='Enable banned phrase alerts (manual moderation)',variable=self.mod,command=self.setmod).pack(anchor='w')
  p=self.pages['Appearance']; self.theme=tk.StringVar(value=self.cfg['theme']); ttk.Label(p,text='Theme').pack(anchor='w'); ttk.Combobox(p,textvariable=self.theme,values=['Dark','Light'],state='readonly').pack(anchor='w'); ttk.Button(p,text='Choose accent color',command=self.color).pack(anchor='w',pady=10); self.font=tk.StringVar(value=str(self.cfg['font'])); ttk.Label(p,text='Font size (9–20)').pack(anchor='w'); ttk.Entry(p,textvariable=self.font).pack(anchor='w'); ttk.Button(p,text='Apply appearance',command=self.appearance).pack(anchor='w',pady=10)
  p=self.pages['Connection']; self.fields={}
  for key,label in [('channel','Twitch channel'),('username','Bot account username'),('token','Manual access token (optional, not saved)'),('client_id','Twitch application Client ID')]:
   ttk.Label(p,text=label).pack(anchor='w',pady=(10,2)); v=tk.StringVar(value=self.cfg.get(key,'')); self.fields[key]=v; ttk.Entry(p,textvariable=v,show='*' if key=='token' else '').pack(fill='x')
  ttk.Button(p,text='Login with Twitch',style='Accent.TButton',command=self.login).pack(anchor='w',pady=5); ttk.Button(p,text='Use saved Twitch login',command=self.saved_login).pack(anchor='w'); ttk.Button(p,text='Forget saved login / cancel authorization',command=self.logout).pack(anchor='w',pady=5)
  ttk.Button(p,text='Connect',command=self.connect).pack(anchor='w',pady=10); ttk.Button(p,text='Disconnect',command=self.disconnect).pack(anchor='w'); self.refresh()
 def setmod(self): self.cfg['moderation']=self.mod.get(); self.save()
 def color(self):
  c=colorchooser.askcolor(self.cfg['accent'])[1]
  if c:self.cfg['accent']=c; self.save(); self.apply()
 def appearance(self):
  try: self.cfg['font']=max(9,min(20,int(self.font.get())))
  except ValueError:return messagebox.showerror('Invalid','Enter a font size.')
  self.cfg['theme']=self.theme.get(); self.save(); self.apply()
 def apply(self):
  redesign.apply(self)
 def refresh(self):
  for name,rows in [('commands',[(k,v['reply'],v['role'],v['cooldown']) for k,v in self.cfg['commands'].items()]),('timers',[(v['message'],v['seconds']) for v in self.cfg['timers']]),('moderation',[(v,) for v in self.cfg['banned']])]:
   t=getattr(self,name); t.delete(*t.get_children())
   for i,r in enumerate(rows):t.insert('','end',iid=str(i),values=r)
 def edit(self,name,editing):
  t=getattr(self,name.lower()); sel=t.selection(); i=int(sel[0]) if sel else -1
  if editing and i<0:return
  old=t.item(sel[0],'values') if editing else (); ask=lambda label,j,default='':simpledialog.askstring(name,label,initialvalue=old[j] if editing else default,parent=self.root)
  a=ask('Command (e.g. !hello)' if name=='Commands' else 'Message' if name=='Timers' else 'Blocked phrase',0)
  if not a or not a.strip():return
  a=a.strip()
  if name=='Commands':
   a=a.lower(); b=ask('Reply: use {user} or {channel}',1); role=ask('Permission: Everyone, Subscriber, VIP, Moderator, Broadcaster',2,'Everyone'); cd=ask('Cooldown seconds',3,'10')
   if b is None or role is None or cd is None:return
   if not re.fullmatch(r'!\w+',a) or role not in ['Everyone','Subscriber','VIP','Moderator','Broadcaster'] or not cd.isdigit():return messagebox.showerror('Invalid','Check command, permission and cooldown.')
   if a in self.cfg['commands'] and (not editing or a!=old[0]):return messagebox.showerror('Duplicate','Command already exists.')
   if editing:self.cfg['commands'].pop(old[0])
   self.cfg['commands'][a]={'reply':b,'role':role,'cooldown':int(cd)}
  elif name=='Timers':
   s=ask('Interval in seconds (minimum 30)',1,'300')
   if s is None:return
   if not s.isdigit() or int(s)<30:return messagebox.showerror('Invalid','Minimum 30 seconds.')
   v={'message':a,'seconds':int(s)}
   if editing:self.cfg['timers'][i]=v
   else:self.cfg['timers'].append(v)
  else:
   if editing:self.cfg['banned'][i]=a
   else:self.cfg['banned'].append(a)
  self.due.clear(); self.save(); self.refresh()
 def delete(self,name):
  t=getattr(self,name.lower()); s=t.selection()
  if not s:return
  i=int(s[0]); k={'Commands':'commands','Timers':'timers','Moderation':'banned'}[name]; data=self.cfg[k]
  if isinstance(data,dict):data.pop(list(data)[i])
  else:data.pop(i)
  self.due.clear(); self.save(); self.refresh()
 def client(self):
  c=self.fields['client_id'].get().strip()
  if not re.fullmatch(r'[A-Za-z0-9]+',c): raise ValueError('Enter your Twitch application Client ID.')
  self.cfg['client_id']=c; self.save(); return c
 def login(self): self.begin_auth('device')
 def saved_login(self): self.begin_auth('saved')
 def begin_auth(self,mode):
  if self.auth_busy or (self.thread and self.thread.is_alive()):return
  try: client=self.client()
  except ValueError as e:return messagebox.showerror('Twitch login',str(e))
  self.auth_busy=True; self.auth_stop.clear(); self.status.configure(text='Authorizing…'); self.log('Starting Twitch authorization…')
  def task():
   try:
    if mode=='device': tokens,info=auth.device_login(client,lambda url,code:self.events.put(('device',(url,code))),self.auth_stop)
    else:
     tokens=auth.load(client)
     if not tokens:raise ValueError('No saved login. Use Login with Twitch first.')
     tokens,info=auth.renew(client,tokens)
    if not self.auth_stop.is_set():self.events.put(('authorized',(client,tokens['access_token'],info['login'])))
   except Exception as e:self.events.put(('auth_error',str(e)))
   finally:self.events.put(('auth_done',None))
  threading.Thread(target=task,daemon=True).start()
 def logout(self):
  self.auth_stop.set(); self.disconnect(); self.auth_client=None; self.fields['token'].set('')
  if self.auth_busy:return messagebox.showinfo('Login','Authorization canceled. Click again after it finishes to remove saved credentials.')
  try:auth.forget(self.client()); self.log('Saved login removed from credential storage.')
  except Exception as e:messagebox.showerror('Login',str(e))
 def connect(self):
  if self.auth_busy or (self.thread and self.thread.is_alive()):return
  token=self.fields['token'].get().strip().removeprefix('oauth:')
  if not token:return self.saved_login()
  self.auth_busy=True; self.auth_stop.clear(); self.status.configure(text='Validating…')
  def task():
   try:
    info=auth.validate(token); self.events.put(('authorized',(None,token,info['login'])))
   except Exception as e:self.events.put(('auth_error',str(e)))
   finally:self.events.put(('auth_done',None))
  threading.Thread(target=task,daemon=True).start()
 def start_connection(self,u,token):
  c=self.fields['channel'].get().strip().lower().lstrip('#') or u
  if not re.fullmatch(r'[a-z0-9_]+',c):return messagebox.showerror('Connection','Invalid channel name.')
  self.fields['channel'].set(c); self.fields['username'].set(u); self.fields['token'].set(''); self.cfg.update(username=u,channel=c); self.save(); self.stop.clear(); self.status.configure(text='Connecting…'); self.thread=threading.Thread(target=self.worker,args=(u,c,token),daemon=True); self.thread.start()
 def raw(self,line):
  with self.lock:
   if not self.sock:raise OSError('Not connected')
   self.sock.sendall((line+'\r\n').encode())
 def worker(self,u,c,token):
  try:
   self.events.put(('stage','Opening Twitch TLS connection…'))
   with socket.create_connection(('irc.chat.twitch.tv',6697),timeout=10) as base:
    with ssl.create_default_context().wrap_socket(base,server_hostname='irc.chat.twitch.tv') as s:
     self.sock=s; s.settimeout(1); self.events.put(('stage','Authenticating Twitch chat…'))
     self.raw('CAP REQ :twitch.tv/tags twitch.tv/commands twitch.tv/membership'); self.raw('PASS oauth:'+token); self.raw('NICK '+u)
     buf=b''; joined=False; authenticated=False; deadline=time.monotonic()+15
     while not self.stop.is_set():
      if not joined and time.monotonic()>deadline:raise TimeoutError('Twitch did not confirm '+('channel join' if authenticated else 'IRC login')+' within 15 seconds.')
      try: chunk=s.recv(8192)
      except socket.timeout:continue
      if not chunk:raise OSError('Twitch closed the chat connection.')
      buf+=chunk
      while b'\r\n' in buf:
       line,buf=buf.split(b'\r\n',1); line=line.decode('utf-8','replace')
       if line.startswith('PING'):self.raw('PONG'+line[4:]); continue
       if 'Login authentication failed' in line or 'Improperly formatted auth' in line:raise ValueError('Authentication failed. Check token and account.')
       if ' 001 ' in line and not authenticated:
        authenticated=True; deadline=time.monotonic()+15; self.events.put(('stage','Joining #'+c+'…')); self.raw('JOIN #'+c)
       own_join=re.match(r'^:'+re.escape(u)+r'![^ ]+ JOIN #'+re.escape(c)+r'$',line,re.I)
       roomstate=re.search(r' ROOMSTATE #'+re.escape(c)+r'(?: |$)',line,re.I)
       names_end=re.search(r' 366 [^ ]+ #'+re.escape(c)+r'(?: |$)',line,re.I)
       if authenticated and not joined and (own_join or roomstate or names_end):
        joined=True; self.events.put(('online','Connected to #'+c))
       if ' PRIVMSG ' in line:self.events.put(('chat',line))
       if ' USERNOTICE ' in line:self.events.put(('alert_notice',line))
       if ' NOTICE ' in line:self.events.put(('log','Twitch notice: '+line.split(' :')[-1]))
       if ' RECONNECT' in line:raise OSError('Twitch requested reconnection. Click Connect again.')
  except Exception as e:
   if not self.stop.is_set():self.events.put(('log','Connection ended: '+str(e)))
  finally:self.sock=None; self.events.put(('offline','Disconnected'))
 def disconnect(self):
  self.auth_stop.set(); self.stop.set(); self.connected=False; self.status.configure(text='Disconnecting…' if self.thread and self.thread.is_alive() else 'Offline')
  if self.sock:
   try:self.sock.shutdown(socket.SHUT_RDWR)
   except OSError:pass
 def log(self,s):
  self.studio.log(s)
  self.chat.configure(state='normal'); self.chat.insert('end',s+'\n'); self.chat.see('end'); self.chat.configure(state='disabled')
 def send(self,s):
  if not self.connected:return False
  s=' '.join(s.splitlines()).strip()
  if not s:return False
  now=time.monotonic()
  if now-getattr(self,'lastsend',-100)<1.6:return False
  try:self.raw('PRIVMSG #'+self.cfg['channel']+' :'+s.encode()[:400].decode('utf-8','ignore')); self.lastsend=now; self.sent+=1; self.log('BOT: '+s); return True
  except OSError:return False
 def manual(self):
  if self.send(self.msg.get()):self.msg.delete(0,'end')
  else:self.log('Message not sent: offline, empty or rate limited.')
 def handle(self,line):
  m=re.match(r'(?:@([^ ]+) )?:([^! ]+)!\S+ PRIVMSG #\S+ :(.*)',line)
  if not m:return
  tags,user,msg=m.groups(); tags=dict(x.split('=',1) for x in (tags or '').split(';') if '=' in x); badges={x.split('/')[0] for x in tags.get('badges','').split(',')}; self.count+=1; self.log(user+': '+msg)
  if tags.get('bits','').isdigit() and int(tags['bits'])>0:self.alerts.push('Bits',user+' • '+tags['bits'])
  if user.lower()==self.cfg['username']:return
  if self.cfg['moderation'] and not badges.intersection({'moderator','broadcaster'}) and any(w.casefold() in msg.casefold() for w in self.cfg['banned']):
   # IRC slash moderation commands are no longer supported; flag locally.
   self.log('FILTER MATCH: '+user+' (manual moderation required)'); return
  cmd=msg.split(' ',1)[0].lower(); v=self.cfg['commands'].get(cmd)
  if not v:return
  role=v['role']; allowed=role=='Everyone' or 'broadcaster' in badges or role=='Moderator' and 'moderator' in badges or role=='VIP' and 'vip' in badges or role=='Subscriber' and bool(badges.intersection({'subscriber','founder'}))
  now=time.monotonic()
  if allowed and now-self.last.get(cmd,-1e9)>=v['cooldown'] and self.send(v['reply'].replace('{user}',user).replace('{channel}',self.cfg['channel'])):self.last[cmd]=now
 def poll(self):
  for _ in range(100):
   try:k,v=self.events.get_nowait()
   except queue.Empty:break
   if k=='device':
    url,code=v; self.log('Twitch authorization code: '+code); self.status.configure(text='Waiting for browser authorization…'); threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start(); self.tabs.select(self.pages['Dashboard'])
   elif k=='authorized':
    if not self.auth_stop.is_set():
     self.auth_client,token,user=v; self.log('OAuth token validated for '+user); self.next_check=time.monotonic()+3600; self.start_connection(user,token)
   elif k=='auth_error':self.status.configure(text='Offline'); self.log('Authentication: '+v); messagebox.showerror('Twitch authentication',v)
   elif k=='auth_done':self.auth_busy=False
   elif k=='stage':self.status.configure(text=v); self.log(v)
   elif k=='chat':self.handle(v)
   elif k=='alert_notice':self.alerts.notice(v)
   elif k in ('online','offline'):self.connected=k=='online'; self.status.configure(text='Connected' if self.connected else 'Offline'); self.due.clear(); self.log(v)
   else:self.log(v)
  if self.connected:
   now=time.monotonic()
   for i,t in enumerate(self.cfg['timers']):
    if i not in self.due:self.due[i]=now+t['seconds']
    if now>=self.due[i] and self.send(t['message']):self.due[i]=now+t['seconds']
  self.stats.configure(text=f'Messages: {self.count} | Sent: {self.sent}'); self.root.after(150,self.poll)
 def close(self):
  if hasattr(self,"studio"):
   if self.studio.recording: self.studio.toggle_record()
   self.studio.live.close()
   self.studio.capture.close()
  self.auth_stop.set(); self.disconnect(); self.root.destroy()
if __name__=='__main__':App().root.mainloop()
