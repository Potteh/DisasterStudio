from updater import VERSION
import auth
from update_ui import open_updates
from plugins import Plugins
from plugins_ui import manage_plugins
import copy, json, queue, threading, time, re, os, tempfile, shutil, collections
from PySide6.QtCore import Qt, QTimer, QByteArray
from PySide6.QtGui import QImage, QPixmap, QColor, QPainter, QPen, QAction, QShortcut, QKeySequence
from PySide6.QtWidgets import *
from bot import App, DEFAULT, FILE
from capture import Capture
from window_capture import windows
from scenes import source
from visual import Canvas
from source_filter_ui import edit as edit_filters
from mixer import Mixer
from live import Live
from audio import Audio, mux
from alerts import Alerts
from alert_designer import Designer, render
from browser import Browsers
import keyring
from twitch_events import Follows
from chatter import Chatter
from entrance_ui import entrance_settings
from loyalty import Loyalty
from loyalty_ui import loyalty_settings
from channel_manager import open_manager
from performance import Performance
from replay import Replay
from profiles import Collections
from profiles_ui import manage as manage_profiles

class Field:
 def __init__(self,w): self.w=w
 def get(self): return self.w.text()
 def set(self,v): self.w.setText(v)
class Status:
 def __init__(self,w): self.w=w
 def configure(self,**kw): self.w.setText(kw['text'])
class AlertEngine(Alerts):
 def render(self,frame):return render(self,frame)
 def push(self,kind,user,override=None):
  with self.lock:
   if self.cfg["enabled"]:self.pending.append((kind,str(user)[:60],copy.deepcopy(override)))
 def __init__(self,app):
  self.app=app; self.lock=threading.Lock(); self.pending=collections.deque(maxlen=30); self.current=None; self.cfg=app.cfg.setdefault('alerts',dict(enabled=True,duration=5,position='Top',accent='#9146ff'))
class Window(QMainWindow):
 # Reuse UI-independent IRC and command processing methods.
 for name in ('raw','worker','send','handle','save'):
  locals()[name]=getattr(App,name)
 def __init__(self):
  super().__init__(); self.setWindowTitle('Disaster Studio v'+VERSION); self.resize(1280,760); self.cfg=copy.deepcopy(DEFAULT)
  try:self.cfg.update(json.loads(FILE.read_text()))
  except (OSError,ValueError):pass
  self.cfg['client_id']=self.cfg.get('client_id') or auth.DEFAULT_CLIENT_ID
  self.events=queue.Queue(); self.follows=Follows(lambda k,v:self.events.put((k,v))); self.sock=None; self.stop=threading.Event(); self.thread=None; self.lock=threading.Lock(); self.last={}; self.count=0; self.sent=0; self.due={}; self.connected=False; self.auth_stop=threading.Event(); self.auth_busy=False; self.channel_session=None
  self.data=self.cfg.setdefault('studio',dict(scenes={'Gameplay':[source('Display','Capture')]},selected='Gameplay')); self.capture=Capture(); self.browsers=Browsers(self.capture.composer); self.browser_timer=QTimer(self); self.browser_timer.timeout.connect(self.refresh_browsers); self.browser_timer.start(150); self.live=Live(); self.replay=Replay(lambda msg:self.events.put(("log",msg))); self.capture.on_frame=self.offer_frame; self.mixer=Mixer(self.data.setdefault('mixer',{})); self.alerts=AlertEngine(self); self.capture.alerts=self.alerts; self.audio=Audio(); self.recording=False; self.finalizing=False; self.active=False; self.params=(1280,720,30)
  self.opts=self.data.setdefault('qt_capture',dict(kind='Display',index=1,webcam=0,res='1280x720',fps=30,mic=True,desktop=False))
  self.collections=Collections(self.data)
  self.view_menu=self.menuBar().addMenu('Workspace'); self.view_menu.addAction('Profiles & scene collections',lambda:manage_profiles(self)); self.docks=[]; self.nav_buttons=[]; central=QWidget(); self.setCentralWidget(central); layout=QHBoxLayout(central); layout.setContentsMargins(8,8,8,8); nav=QVBoxLayout(); layout.addLayout(nav); self.stack=QStackedWidget(); layout.addWidget(self.stack,1)
  self.preview=Canvas(self); self.preview.setAlignment(Qt.AlignCenter); self.preview.setMinimumSize(240,135); self.preview.setObjectName('preview'); self.preview.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored); preview_page=QWidget(); pv=QVBoxLayout(preview_page); heading=QLabel('PROGRAM  /  Live preview'); heading.setObjectName('section'); pv.addWidget(heading); pv.addWidget(self.preview,1); self.stack.addWidget(preview_page); self.last_image=None
  self.studio_mode=False; self.program_items=copy.deepcopy(self.items()); self.draft=Canvas(self,True); self.draft.setAlignment(Qt.AlignCenter); self.draft.setObjectName('preview'); self.draft.setMinimumSize(160,90); self.draft.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored); self.draft.hide()
  pv.removeWidget(self.preview); pair=QHBoxLayout(); pair.addWidget(self.draft,1); pair.addWidget(self.preview,1); pv.addLayout(pair,1)
  tr=QHBoxLayout(); self.mode_button=self.button('Studio mode',self.toggle_studio); self.mode_button.setCheckable(True); tr.addWidget(self.mode_button); self.transition_kind=self.combo(['Cut','Fade','Slide'],'Fade'); tr.addWidget(self.transition_kind); self.duration=QSpinBox(); self.duration.setRange(100,3000); self.duration.setValue(350); self.duration.setSuffix(' ms'); tr.addWidget(self.duration); self.take_button=self.button('Take → Program',self.take_scene); self.take_button.setEnabled(False); tr.addWidget(self.take_button); pv.addLayout(tr)
  self.shortcuts=[]
  for idx in range(9):
   shortcut=QShortcut(QKeySequence(f'Ctrl+{idx+1}'),self); shortcut.activated.connect(lambda idx=idx:self.hot_scene(idx)); self.shortcuts.append(shortcut)
  shortcut=QShortcut(QKeySequence('Ctrl+Return'),self); shortcut.activated.connect(self.take_scene); self.shortcuts.append(shortcut)
  brand=QLabel('DS  /  STUDIO'); brand.setObjectName('brand'); brand.setAlignment(Qt.AlignCenter); nav.addWidget(brand)
  for title,fn in [('Studio',lambda:self.page(0)),('Chatbot',lambda:self.page(1)),('Alerts',lambda:self.page(2)),('Connection',lambda:self.page(3)),('Appearance',lambda:self.page(4)),('Channel',lambda:open_manager(self))]: 
   b=self.button(title,fn); b.setCheckable(True); b.setObjectName('nav'); self.nav_buttons.append(b); nav.addWidget(b)
  self.nav_buttons[0].setChecked(True)
  nav.addStretch(); self.chat=QPlainTextEdit(); self.chat.setMaximumBlockCount(1500); self.chat.setReadOnly(True); chatbox=QWidget(); cl=QVBoxLayout(chatbox); cl.addWidget(self.chat); self.msg=QLineEdit(); self.msg.setPlaceholderText('Send a message'); self.msg.returnPressed.connect(self.manual); cl.addWidget(self.msg); cl.addWidget(self.button('Send',self.manual)); self.dock('Live chat',chatbox,Qt.RightDockWidgetArea)
  self.scenes=QListWidget(); self.sources=QListWidget(); self.sources.itemDoubleClicked.connect(lambda _:self.source_properties()); self.sources.currentRowChanged.connect(lambda _: (self.preview.update(),self.draft.update())); self.scenes.currentTextChanged.connect(self.select_scene)
  for title,widget,actions in [('Scenes',self.scenes,[('+ Add',self.add_scene),('Remove',self.remove_scene)]),('Sources',self.sources,[('+ Add',self.add_source),('Edit',self.edit_source),('Hide',lambda:self.flag('visible')),('Lock',lambda:self.flag('locked')),('Up',lambda:self.layer(1)),('Down',lambda:self.layer(-1)),('Remove',self.remove_source)])]:
   p=QWidget(); l=QVBoxLayout(p); l.addWidget(widget); r=QGridLayout(); l.addLayout(r)
   for i,(t,f) in enumerate(actions):r.addWidget(self.button(t,f),i//4,i%4)
   self.dock(title,p,Qt.BottomDockWidgetArea)
   widget.setContextMenuPolicy(Qt.CustomContextMenu); widget.customContextMenuRequested.connect(lambda pos,w=widget,a=actions:self.context(w,pos,a))
   if title=='Scenes':
    for t,f in [('Rename',self.rename_scene),('Duplicate',self.duplicate_scene)]:
     r.addWidget(self.button(t,f),0,r.count())
   else:
    for j,(t,f) in enumerate(actions):
     b=r.itemAt(j).widget(); b.setText(['＋','✎','◉','▣','↑','↓','−'][j]); b.setToolTip(t)
     r.removeWidget(b); r.addWidget(b,0,j)
  p=QWidget(); l=QVBoxLayout(p); self.meters={}
  for n,title in [('mic','Microphone'),('desktop','Desktop audio'),('alerts','Alert / reward audio')]:
   l.addWidget(QLabel(title)); meter=QProgressBar(); meter.setRange(0,100); l.addWidget(meter); self.meters[n]=meter; s=QSlider(Qt.Horizontal); s.setRange(0,200); s.setValue(int(self.mixer.settings[n]['gain']*100)); s.valueChanged.connect(lambda v,n=n:self.mix(n,'gain',v/100)); l.addWidget(s); c=QCheckBox('Mute'); c.setChecked(self.mixer.settings[n]['mute']); c.toggled.connect(lambda v,n=n:self.mix(n,'mute',v)); l.addWidget(c)
  monitor=QCheckBox('Monitor alerts locally (headphones)'); monitor.setChecked(self.mixer.settings['alerts']['monitor']); monitor.toggled.connect(lambda v:self.mix('alerts','monitor',v)); l.addWidget(monitor)
  l.addWidget(self.button('Mixer settings',self.mixer_dialog)); self.dock('Audio mixer',p,Qt.BottomDockWidgetArea)
  self.bar=QToolBar(); self.bar.setMovable(False); self.addToolBar(Qt.BottomToolBarArea,self.bar); self.state=QLabel('Offline'); self.status=Status(self.state); self.bar.addWidget(self.state); self.stats=QLabel(''); self.bar.addWidget(self.stats); self.bar.addWidget(self.button('Stats',self.open_performance)); spacer=QWidget(); spacer.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Preferred); self.bar.addWidget(spacer); self.controls={}
  for t,f in [('Settings',self.settings),('Preview / stop',self.toggle_capture),('Record / stop',self.toggle_record),('Stop stream',self.live.close),('Go live',self.stream)]:
   b=self.button(t,f); self.controls[t]=b; self.bar.addWidget(b)
   if t=='Go live':b.setObjectName('primary')
   if t=='Record / stop':b.setObjectName('record')
  self.plugins=Plugins(FILE.parent/"plugins",self.cfg.setdefault("plugins",{}),self.send,self.log); self.chatter=Chatter(self); self.loyalty=Loyalty(self,FILE.with_name("loyalty.sqlite3")); self.build_bot(); self.build_alerts(); self.build_connection(); self.build_appearance(); self.refresh_scenes(); self.style_ui(); self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(40)
  for name in self.plugins.config.get("enabled",[]):self.plugins.load(name)
  if self.data.get('qt_layout_v14'):self.restoreState(QByteArray.fromBase64(self.data['qt_layout_v14'].encode()))
  else:QTimer.singleShot(0,self.default_sizes)
  self.view_menu.addAction('Reset layout',self.reset_layout)
  self.view_menu.addAction('Replay buffer',self.replay_dialog)
  self.view_menu.addAction('Plugins',lambda:manage_plugins(self))
  self.menuBar().addMenu('Help').addAction('Check for updates',lambda:open_updates(self))
  shortcut=QShortcut(QKeySequence('Ctrl+Shift+S'),self); shortcut.activated.connect(self.save_replay); self.shortcuts.append(shortcut)
 def offer_frame(self,frame):
  self.live.offer(frame); self.replay.offer(frame)
 def replay_dialog(self):
  d,l=self.form('Replay buffer (video only)'); cfg=self.data.setdefault('replay',{})
  seconds=QSpinBox(); seconds.setRange(5,120); seconds.setValue(cfg.get('seconds',30)); l.addRow('Duration (seconds)',seconds)
  memory=QSpinBox(); memory.setRange(32,512); memory.setValue(cfg.get('memory',128)); l.addRow('Buffer limit (MiB)',memory)
  folder=QLineEdit(cfg.get('folder',os.path.expanduser('~/Videos'))); l.addRow('Clip folder',folder)
  l.addRow(self.button('Browse',lambda:folder.setText(QFileDialog.getExistingDirectory(d,'Clip folder',folder.text()) or folder.text())))
  duration,size=self.replay.status(); l.addRow(QLabel(f'Buffered: {duration:.1f}s / {size:.1f} MiB'))
  def start():
   if not self.active:return self.log('Start preview first')
   cfg.update(seconds=seconds.value(),memory=memory.value(),folder=folder.text()); self.save(); self.replay.start(seconds.value(),memory.value(),self.params[2]); self.log('Replay buffer started (video only)'); d.accept()
  l.addRow(self.button('Start / restart buffer',start)); l.addRow(self.button('Stop buffer',lambda:(self.replay.stop(),d.accept()))); l.addRow(self.button('Save replay',self.save_replay)); d.exec()
 def save_replay(self):
  try:
   folder=self.data.get('replay',{}).get('folder',os.path.expanduser('~/Videos')); os.makedirs(folder,exist_ok=True)
   path=os.path.join(folder,time.strftime('Replay-%Y%m%d-%H%M%S')+f'-{time.time_ns()%1000000000:09d}.mp4'); self.replay.save(path); self.log('Saving replay…')
  except Exception as e:self.log(str(e))
 def context(self,w,pos,actions):
  item=w.itemAt(pos)
  if item:w.setCurrentItem(item)
  menu=QMenu(w)
  for title,fn in actions+([('Rename',self.rename_scene),('Duplicate',self.duplicate_scene)] if w is self.scenes else [('Properties',self.source_properties),('Fit to canvas',self.fit_source),('Filters',self.source_filters),('Undo source edit',lambda:self.source_history(False)),('Redo source edit',lambda:self.source_history(True))]):menu.addAction(title,fn)
  menu.exec(w.mapToGlobal(pos))
 def rename_scene(self):
  old=self.data['selected']; n,ok=QInputDialog.getText(self,'Rename scene','Name',text=old); n=n.strip()
  if ok and n and n!=old and n not in self.data['scenes']:
   self.data['scenes']={n if k==old else k:v for k,v in self.data['scenes'].items()}; self.data['selected']=n; self.refresh_scenes(); self.save()
 def duplicate_scene(self):
  old=self.data['selected']; n,ok=QInputDialog.getText(self,'Duplicate scene','Name',text=old+' copy'); n=n.strip()
  if ok and n and n not in self.data['scenes']:
   self.data['scenes'][n]=copy.deepcopy(self.items()); self.data['selected']=n; self.refresh_scenes(); self.save()
 def checkpoint(self):
  if not hasattr(self,'source_undo'):self.source_undo={}; self.source_redo={}
  n=self.data['selected']; stack=self.source_undo.setdefault(n,[]); stack.append(copy.deepcopy(self.items())); del stack[:-50]; self.source_redo[n]=[]
 def source_history(self,redo):
  if not hasattr(self,'source_undo'):return
  n=self.data['selected']; a,b=(self.source_redo,self.source_undo) if redo else (self.source_undo,self.source_redo); stack=a.get(n,[])
  if not stack:return
  b.setdefault(n,[]).append(copy.deepcopy(self.items())); self.data['scenes'][n]=stack.pop(); self.update_sources(); self.save()
 def source_filters(self):
  i=self.sources.currentRow()
  if i<0 or self.items()[i]['locked']:return
  values=edit_filters(self,self.items()[i])
  if values is not None:self.checkpoint(); self.items()[i].update(values); self.update_sources(i); self.save()
 def fit_source(self):
  i=self.sources.currentRow()
  if i>=0 and not self.items()[i]['locked']:
   self.checkpoint(); self.items()[i].update(x=0.,y=0.,w=1.,h=1.); self.update_sources(i); self.save()
 def default_sizes(self):
  self.resizeDocks([self.docks[0]],[340],Qt.Horizontal); self.resizeDocks(self.docks[1:],[240,400,300],Qt.Horizontal)
 def reset_layout(self):
  for d in self.docks:
   d.setFloating(False); self.addDockWidget(Qt.RightDockWidgetArea if d.objectName()=='Live chat' else Qt.BottomDockWidgetArea,d); d.show()
  self.resizeDocks([self.docks[0]],[340],Qt.Horizontal); self.resizeDocks(self.docks[1:],[240,400,300],Qt.Horizontal); self.page(0)
 def button(self,t,f):
  b=QPushButton(t); b.clicked.connect(lambda checked=False:f()); return b
 def dock(self,t,w,area):
  d=QDockWidget(t,self); d.setObjectName(t); d.setWidget(w); self.addDockWidget(area,d); self.docks.append(d); self.view_menu.addAction(d.toggleViewAction())
 def page(self,i):
  self.stack.setCurrentIndex(i)
  for j,b in enumerate(self.nav_buttons):b.setChecked(i==j)
  for d in self.docks:d.setVisible(i==0 or d.objectName()=='Live chat')
 def style_ui(self):
  theme=self.cfg.get('theme','Dark'); a=self.cfg.get('accent','#9146ff'); a=a if QColor(a).isValid() else '#9146ff'
  if theme=='Twitch':a='#9146ff'
  bg,panel,fg,border=('#eef0f5','#ffffff','#202432','#cbd1dd') if theme=='Light' else ('#080808','#151515','#f1f1f1','#303030') if theme=='AMOLED' else ('#101218','#1c202a','#e7eaf2','#343a49')
  self.setStyleSheet(f"""QWidget {{background:{bg};color:{fg};font: {self.cfg.get('font',11)}pt 'Segoe UI';}} QDockWidget::title {{background:{panel};padding:8px;font-weight:600;}} QPushButton,QLineEdit,QComboBox,QSpinBox {{background:{panel};border:1px solid {border};border-radius:8px;padding:8px;}} QPushButton:hover {{border-color:{a};}} QPushButton:disabled {{color:#858995;}} QPushButton#nav:checked,QPushButton#primary {{background:{a};color:white;font-weight:600;}} QPushButton#record {{border-color:#d65b65;}} QLabel#section {{font-weight:600;padding:6px;}} QLabel#brand {{font-size:15px;font-weight:700;color:{a};padding:10px;}} QListWidget,QPlainTextEdit,QTableWidget {{background:{panel};border:0;border-radius:8px;}} QListWidget::item {{padding:8px;margin:2px;border-radius:5px;}} QListWidget::item:selected {{background:{a};color:white;}} QProgressBar {{border:0;background:#333846;border-radius:4px;text-align:center;}} QProgressBar::chunk {{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #22c55e,stop:0.72 #22c55e,stop:0.86 #eab308,stop:1 #ef4444);border-radius:4px;}} QSlider::groove:horizontal {{height:6px;background:{border};border-radius:3px;}} QSlider::handle:horizontal {{background:{a};width:14px;margin:-5px 0;border-radius:7px;}} QLabel#preview {{background:#08090d;color:#b9bdcb;}} QToolBar {{spacing:8px;padding:10px;}} QToolBar QPushButton {{min-height:24px; padding:8px 14px;}} QMainWindow::separator {{background:{border};width:5px;height:5px;}}""")

 def log(self,s):self.chat.appendPlainText(time.strftime('%H:%M:%S')+'  '+str(s))
 def manual(self):
  if self.send(self.msg.text()):self.msg.clear()
  else:self.log('Message not sent: offline, empty or rate limited.')
 def mix(self,n,k,v):self.mixer.settings[n][k]=v; self.save()
 def refresh_scenes(self):
  self.scenes.blockSignals(True); self.scenes.clear(); self.scenes.addItems(list(self.data['scenes'])); self.scenes.setCurrentRow(list(self.data['scenes']).index(self.data['selected'])); self.scenes.blockSignals(False); self.update_sources()
 def select_scene(self,n):
  if n in self.data['scenes']:self.data['selected']=n; self.update_sources(); self.save()
 def items(self):return self.data['scenes'][self.data['selected']]
 def update_sources(self,i=-1):
  self.sources.clear(); self.sources.addItems([s['name']+(' · hidden' if not s['visible'] else '')+(' · locked' if s['locked'] else '') for s in self.items()]); self.sources.setCurrentRow(i); self.sync_scene()
 def sync_scene(self):
  if self.studio_mode:self.capture.preview_composer.set(self.items())
  else:self.capture.composer.set(self.items()); self.program_items=copy.deepcopy(self.items())
 def toggle_studio(self):
  self.studio_mode=self.mode_button.isChecked(); self.capture.studio_mode=self.studio_mode; self.draft.setVisible(self.studio_mode); self.take_button.setEnabled(self.studio_mode)
  if not self.studio_mode:
   self.capture.take_request=None; self.capture.transition=None
  self.sync_scene()
 def take_scene(self):
  if not self.studio_mode:return
  self.program_items=copy.deepcopy(self.items()); self.capture.take_request=(self.program_items,self.transition_kind.currentText(),self.duration.value()/1000)
  if not self.active:self.capture.composer.set(self.program_items)
 def hot_scene(self,i):
  if i<self.scenes.count():self.scenes.setCurrentRow(i)
 def add_scene(self):
  n,ok=QInputDialog.getText(self,'Scene','Name'); n=n.strip()
  if ok and n and n not in self.data['scenes']:self.data['scenes'][n]=[source('Display','Capture')]; self.data['selected']=n; self.refresh_scenes(); self.save()
 def remove_scene(self):
  if len(self.data['scenes'])>1 and QMessageBox.question(self,'Remove scene','Remove selected scene?')==QMessageBox.Yes:del self.data['scenes'][self.data['selected']]; self.data['selected']=next(iter(self.data['scenes'])); self.refresh_scenes(); self.save()
 def add_source(self):
  k,ok=QInputDialog.getItem(self,'Source','Type',['Display Capture','Window Capture','Video Capture Device','Image','Video','Text','Browser','Color Source','Capture'],0,False)
  if not ok:return
  v=QFileDialog.getOpenFileName(self,'Media')[0] if k in ('Image','Video') else QInputDialog.getText(self,'Text','Overlay text')[0] if k=='Text' else ''
  if k in ('Display Capture','Window Capture','Video Capture Device','Color Source'):
   v=self.capture_source_value(k)
   if v is None:return
  if k=='Browser':
   v,ok=QInputDialog.getText(self,'Browser source','HTTPS or HTTP URL')
   if not ok or not v.startswith(('https://','http://')):return
  if k!='Capture' and not v:return
  s=source(k,k,v)
  if k not in ('Capture','Display Capture','Window Capture','Color Source'):s.update(x=.1,y=.1,w=.4,h=.25)
  self.checkpoint(); self.items().append(s); self.update_sources(len(self.items())-1); self.save()
 def capture_source_value(self,k,current=''):
  if k=='Window Capture':
   try: choices=list(dict.fromkeys(title for _,title in windows()))
   except Exception:choices=[]
   if not choices:QMessageBox.warning(self,'Window Capture','No available windows'); return None
   v,ok=QInputDialog.getItem(self,k,'Window title (must be unique)',choices,choices.index(current) if current in choices else 0,False)
   return v if ok else None
  if k=='Color Source':
   color=QColorDialog.getColor(QColor(current or '#000000'),self)
   return color.name() if color.isValid() else None
  lo=1 if k=='Display Capture' else 0
  v,ok=QInputDialog.getInt(self,k,'Monitor number (1 = first)' if lo else 'Camera index (0 = first)',int(current or lo),lo,32)
  return str(v) if ok else None
 def source_properties(self):
  i=self.sources.currentRow()
  if i<0:return
  s=self.items()[i]
  if s['locked']:return
  if s['kind'] in ('Display Capture','Window Capture','Video Capture Device','Color Source'):
   v=self.capture_source_value(s['kind'],s['value'])
   if v is not None:self.checkpoint(); s['value']=v; self.update_sources(i); self.save()
  else:self.edit_source()
 def refresh_browsers(self):
  self.browsers.update((self.items()+self.program_items if self.studio_mode else self.items()) if self.active else [],self.params); self.capture.preview_composer.browser_frames=self.capture.composer.browser_frames
 def flag(self,k):
  i=self.sources.currentRow()
  if i>=0:self.checkpoint(); self.items()[i][k]=not self.items()[i][k]; self.update_sources(i); self.save()
 def layer(self,d):
  i=self.sources.currentRow(); j=i+d
  if i>=0 and 0<=j<len(self.items()):self.checkpoint(); s=self.items(); s[i],s[j]=s[j],s[i]; self.update_sources(j); self.save()
 def remove_source(self):
  i=self.sources.currentRow()
  if i>=0:self.checkpoint(); self.items().pop(i); self.update_sources(); self.save()
 def edit_source(self):
  i=self.sources.currentRow()
  if i<0 or self.items()[i]['locked']:return
  s=self.items()[i]; v,ok=QInputDialog.getText(self,'Transform','x,y,width,height (0–1)',text=','.join(str(s[k]) for k in ('x','y','w','h')))
  if not ok:return
  try:
   x,y,w,h=map(float,v.split(',')); assert 0<=x<1 and 0<=y<1 and 0<w<=1-x and 0<h<=1-y
  except Exception:QMessageBox.warning(self,'Transform','Invalid bounds'); return
  self.checkpoint(); s.update(x=x,y=y,w=w,h=h); self.update_sources(i); self.save()
 def drag_source(self,e):
  i=self.sources.currentRow(); target=self.draft if self.studio_mode else self.preview; p=target.pixmap()
  if i<0 or not p or p.isNull() or not e.buttons()&Qt.LeftButton:return
  s=self.items()[i]
  if s['locked']:return
  s['x']=max(0,min(1-s['w'],(e.position().x()-(target.width()-p.width())/2)/p.width())); s['y']=max(0,min(1-s['h'],(e.position().y()-(target.height()-p.height())/2)/p.height())); self.sync_scene()
 def form(self,title):
  d=QDialog(self); d.setWindowTitle(title); d.resize(440,300); return d,QFormLayout(d)
 def combo(self,values,value):
  c=QComboBox(); c.addItems(values); c.setCurrentText(str(value)); return c
 def settings(self):
  d,l=self.form('Capture settings'); fields={}
  for k,values in [('kind',['Display','Webcam','Display + Webcam','Window / Game']),('index',['0','1','2','3']),('webcam',['0','1','2','3']),('res',['854x480','1280x720','1920x1080']),('fps',['15','30','60'])]:
   c=self.combo(values,self.opts[k]); fields[k]=c; l.addRow(k,c)
  picker=QComboBox(); picker.addItem('Select an open window',None)
  def refresh_windows():
   picker.clear(); picker.addItem('Select an open window',None)
   try:
    for hwnd,title in windows():picker.addItem(title,hwnd)
   except Exception as e:self.log(str(e))
   picker.setCurrentIndex(max(0,picker.findData(self.opts.get('window_handle'))))
  refresh_windows(); l.addRow('Window / game',picker); l.addRow(self.button('Refresh windows',refresh_windows))
  for k in ('mic','desktop'):
   c=QCheckBox(); c.setChecked(self.opts[k]); fields[k]=c; l.addRow(k,c)
  l.addRow(self.button('Save',d.accept))
  if d.exec():
   for k,c in fields.items():self.opts[k]=c.isChecked() if isinstance(c,QCheckBox) else int(c.currentText()) if k in ('index','webcam','fps') else c.currentText()
   self.opts['window_handle']=picker.currentData(); self.save()
 def mixer_dialog(self):
  d,l=self.form('Audio devices and filters'); fields=[]
  tabs=QTabWidget(); l.addRow(tabs)
  for n in ('mic','desktop','alerts'):
   page=QWidget(); form=QFormLayout(page); tabs.addTab(page,n.title()); cfg=self.mixer.settings[n]
   if n!='alerts':
    c=QComboBox(); c.addItem('Default','')
    try:
     for dev in self.mixer.devices(n):c.addItem(dev.name,str(dev.id))
    except Exception as e:self.log(str(e))
    c.setCurrentIndex(max(0,c.findData(cfg['device']))); fields.append((n,'device',c)); form.addRow('Device (next session)',c)
   for k,label,lo,hi,step in [('gain_db','Gain (dB)',-30,20,1),('noise_reduction','Adaptive noise reduction (%)',0,100,5),('gate','Gate threshold (linear)',0,1,.01),('compress_db','Compressor threshold (dB)',-60,0,1),('ratio','Compressor ratio',1,20,.5),('limit','Peak ceiling (linear)',0,1,.01),('delay_ms','Audio delay (ms)',0,2000,10)]:
    s=QDoubleSpinBox(); s.setRange(lo,hi); s.setSingleStep(step); s.setValue(cfg[k]); fields.append((n,k,s)); form.addRow(label,s)
   c=QCheckBox(); c.setChecked(cfg['compress']); fields.append((n,'compress',c)); form.addRow('Compressor enabled',c)
   preset=QComboBox(); preset.addItems(['Custom','Clean voice','Noisy room','Reset filters']); form.addRow('Preset',preset)
   def apply(i,n=n):
    if not i:return
    values={'gain_db':0,'noise_reduction':0,'gate':0,'compress_db':-12,'ratio':4,'limit':.95,'delay_ms':0,'compress':False}
    if i in (1,2):values.update(noise_reduction=35 if i==1 else 65,gate=.012 if i==1 else .025,compress=True,compress_db=-18,ratio=3)
    for name,k,w in fields:
     if name==n and k in values:
      if isinstance(w,QCheckBox):w.setChecked(values[k])
      else:w.setValue(values[k])
   preset.currentIndexChanged.connect(apply)
  l.addRow(self.button('Save',d.accept))
  if d.exec():
   for n,k,c in fields:self.mix(n,k,c.currentData() if isinstance(c,QComboBox) else c.isChecked() if isinstance(c,QCheckBox) else c.value())
 def toggle_capture(self):
  if self.active:
   self.replay.stop(); self.live.close(); self.stop_record(); self.capture.close(); self.active=False; self.last_image=None; self.preview.clear(); self.preview.setText('Preview offline'); self.draft.clear(); self.draft.setText('Preview offline'); return
  try:
   index=self.opts['index']
   if self.opts['kind']=='Window / Game':
    index=self.opts.get('window_handle')
    if not index or index not in dict(windows()):raise RuntimeError('Select an open window in Capture settings first')
   w,h=map(int,self.opts['res'].split('x')); self.params=(w,h,self.opts['fps']); self.capture.start(self.opts['kind'],index,*self.params,self.opts['webcam']); self.active=True
  except Exception as e:self.log(str(e))
 def toggle_record(self):
  if self.recording:return self.stop_record()
  if not self.active or self.finalizing or (self.live.thread and self.live.thread.is_alive()):return self.log('Start preview and stop streaming first.')
  path=QFileDialog.getSaveFileName(self,'Recording','','MP4 (*.mp4)')[0]
  if not path:return
  if not path.lower().endswith('.mp4'):path+='.mp4'
  try:
   self.target=path; self.temp=None
   if True:  # Always record an audio track for alerts.
    self.temp=tempfile.mkdtemp(); self.video_path=os.path.join(self.temp,'video.mp4'); self.audio_path=os.path.join(self.temp,'audio.wav'); self.capture.record(self.video_path,*self.params); self.audio.start(self.audio_path,self.opts['mic'],self.opts['desktop'],self.mixer)
   else:self.capture.record(path,*self.params)
   self.recording=True
  except Exception as e:self.log(str(e))
 def stop_record(self):
  if not self.recording:return
  self.capture.end_record(); self.recording=False
  if self.temp:
   self.finalizing=True
   def finish():
    try:
     self.audio.close()
     if self.audio.error:raise RuntimeError(self.audio.error)
     mux(self.video_path,self.audio_path,self.target); shutil.rmtree(self.temp); self.events.put(('log','Recording saved'))
    except Exception as e:self.events.put(('log',f'Recording finalization failed: {e}; raw files: {self.temp}'))
    finally:self.finalizing=False
   threading.Thread(target=finish,daemon=False).start()
  else:self.log('Recording saved')
 def stream(self):
  if not self.active or self.recording or self.finalizing:return self.log('Start preview and stop recording first.')
  d,l=self.form('Go live'); cfg=self.data.setdefault('stream',{}); destinations={'Twitch':'rtmps://live.twitch.tv:443/app','YouTube':'rtmps://a.rtmps.youtube.com/live2','Kick':'','Custom':''}; p=self.combo(list(destinations),cfg.get('platform','Twitch')); endpoint=QLineEdit(cfg.get('endpoint','')); key=QLineEdit(); key.setEchoMode(QLineEdit.Password); enc=self.combo(['Auto','libx264','h264_nvenc','h264_amf','h264_qsv'],cfg.get('encoder','Auto')); rate=QSpinBox(); rate.setRange(500,50000); rate.setValue(cfg.get('bitrate',4500)); remember=QCheckBox('Save key securely')
  for t,w in [('Platform',p),('Server override',endpoint),('Stream key',key),('Encoder',enc),('Bitrate',rate),('',remember)]:l.addRow(t,w)
  quality=self.combo(['Fast','Balanced','Quality'],cfg.get('preset','Balanced')); mode=self.combo(['CBR','VBR'],cfg.get('rate_control','CBR')); kf=QSpinBox(); kf.setRange(1,10); kf.setValue(cfg.get('keyframe',2)); fallback=QCheckBox('Fall back to software if hardware test fails'); fallback.setChecked(cfg.get('fallback',True))
  for label,widget in [('Quality',quality),('Rate control',mode),('Keyframe interval (seconds)',kf),('',fallback)]:l.addRow(label,widget)
  def load():
   try:key.setText(keyring.get_password('DisasterStudioStream',p.currentText()) or '')
   except Exception:self.log('Credential storage unavailable')
  auto=QCheckBox('Use connected Twitch account (no manual key)'); auto.setChecked(True); l.addRow(auto)
  local=QCheckBox('Also save local MKV recording'); l.addRow(local); l.addRow(self.button('Load saved key',load)); l.addRow(self.button('Continue',d.accept))
  if not d.exec():return
  server=endpoint.text().strip() or destinations[p.currentText()]; secret=key.text().strip()
  if p.currentText()=='Twitch' and auto.isChecked() and not secret:
   if not self.channel_session:return self.log('Connect Twitch in Connection first, or enter a manual key.')
   try:
    token,info=self.channel_session; client=info['client_id']
    saved=auth.load(client)
    if saved and saved.get('access_token')==token:
     tokens,fresh=auth.renew(client,saved)
     if fresh.get('user_id')!=info.get('user_id'):raise ValueError('Account changed. Sign in again.')
     token,info=tokens['access_token'],fresh
    secret=auth.stream_key(client,token,info)
    server=destinations['Twitch']; remember.setChecked(False)
   except Exception:return self.log('Twitch authorization failed. Disconnect and sign in again, or enter a manual key.')
  if not server.startswith(('rtmp://','rtmps://')) or not secret or any(c.isspace() for c in server+secret):return self.log('Invalid server or stream key')
  record_path=None
  if local.isChecked():
   record_path=QFileDialog.getSaveFileName(self,'Local recording','','Matroska (*.mkv)')[0]
   if not record_path:return
   if not record_path.lower().endswith('.mkv'):record_path+='.mkv'
   if os.path.exists(record_path):return self.log('Choose a new recording filename.')
   record_path=record_path.replace('\\','/')
  if QMessageBox.question(self,'Broadcast','Broadcast current preview and selected audio devices?')!=QMessageBox.Yes:return
  try:
   if remember.isChecked():keyring.set_password('DisasterStudioStream',p.currentText(),secret)
   cfg.update(platform=p.currentText(),endpoint=endpoint.text(),encoder=enc.currentText(),bitrate=rate.value(),preset=quality.currentText(),rate_control=mode.currentText(),keyframe=kf.value(),fallback=fallback.isChecked()); self.save(); self.chatter.reset(); self.live.start(self.params,server.rstrip('/')+'/'+secret,enc.currentText(),rate.value(),self.opts['mic'],self.opts['desktop'],self.mixer,record_path,quality.currentText(),mode.currentText(),kf.value(),fallback.isChecked())
  except Exception:self.log('Could not start streaming; check settings and encoder.')
 def build_bot(self):
  p=QWidget(); l=QVBoxLayout(p); l.addWidget(QLabel('Chatbot automation')); l.addWidget(self.button('First-time chatter settings',self.chatter_settings)); l.addWidget(self.button('Personalized entrance alerts',lambda:entrance_settings(self))); l.addWidget(self.button("Loyalty & rewards",lambda:loyalty_settings(self))); self.bot_tables={}
  for k,cols in [('commands',['Command','Reply','Role','Cooldown']),('timers',['Message','Seconds']),('banned',['Phrase'])]:
   l.addWidget(QLabel(k.title())); t=QTableWidget(0,len(cols)); t.setHorizontalHeaderLabels(cols); t.horizontalHeader().setStretchLastSection(True); t.setEditTriggers(QAbstractItemView.NoEditTriggers); l.addWidget(t); self.bot_tables[k]=t; r=QHBoxLayout(); l.addLayout(r); r.addWidget(self.button('Add / edit',lambda k=k:self.bot_edit(k))); r.addWidget(self.button('Delete',lambda k=k:self.bot_delete(k)))
  c=QCheckBox('Enable banned phrase alerts'); c.setChecked(self.cfg['moderation']); c.toggled.connect(lambda v:self.set_cfg('moderation',v)); l.addWidget(c); self.stack.addWidget(p); self.bot_refresh()
 def chatter_settings(self):
  d,l=self.form('First-time chatter settings'); fields={}
  for kind in ('New chatter','Returning chatter'):
   p=self.chatter.cfg.get(kind,{}); enabled=QCheckBox('Enable '+kind.lower()); enabled.setChecked(p.get('enabled',False)); l.addRow(enabled)
   msg=QLineEdit(p.get('message','Welcome {user}!' if kind=='New chatter' else 'Welcome back {user}!')); l.addRow('Chat message (blank disables)',msg)
   delay=QSpinBox(); delay.setRange(0,600); delay.setValue(p.get('delay',0)); delay.setSuffix(' seconds'); l.addRow('Welcome delay',delay); fields[kind]=(enabled,msg,delay)
  l.addRow(QLabel('Configure custom sounds and overlays on the Alerts page.'))
  l.addRow(self.button('Reset session chatter history',self.chatter.reset)); l.addRow(self.button('Save',d.accept))
  if d.exec():
   for kind,(enabled,msg,delay) in fields.items():self.chatter.cfg[kind]=dict(enabled=enabled.isChecked(),message=msg.text(),delay=delay.value())
   self.save()
 def set_cfg(self,k,v):self.cfg[k]=v; self.save()
 def bot_refresh(self):
  for k,rows in [('commands',[(n,v['reply'],v['role'],v['cooldown']) for n,v in self.cfg['commands'].items()]),('timers',[(v['message'],v['seconds']) for v in self.cfg['timers']]),('banned',[(v,) for v in self.cfg['banned']])]:
   t=self.bot_tables[k]; t.setRowCount(len(rows))
   for i,row in enumerate(rows):
    for j,v in enumerate(row):t.setItem(i,j,QTableWidgetItem(str(v)))
 def bot_edit(self,k):
  t=self.bot_tables[k]; i=t.currentRow(); old=[t.item(i,j).text() for j in range(t.columnCount())] if i>=0 else []; d,l=self.form(k.title()); fields=[]
  for j,label in enumerate({'commands':['Command','Reply','Role','Cooldown'],'timers':['Message','Seconds'],'banned':['Phrase']}[k]):
   w=QLineEdit(old[j] if old else {'Role':'Everyone','Cooldown':'10','Seconds':'300'}.get(label,'')); fields.append(w); l.addRow(label,w)
  l.addRow(self.button('Save',d.accept))
  if not d.exec():return
  v=[w.text().strip() for w in fields]
  try:
   if not v[0]:raise ValueError()
   if k=='commands':
    n=v[0].lower(); assert re.fullmatch(r'!\w+',n) and v[2] in ['Everyone','Subscriber','VIP','Moderator','Broadcaster'] and int(v[3])>=0
    if n in self.cfg[k] and (not old or n!=old[0]):raise ValueError()
    if old:self.cfg[k].pop(old[0])
    self.cfg[k][n]=dict(reply=v[1],role=v[2],cooldown=int(v[3]))
   else:
    if k=='timers':assert int(v[1])>=30
    val=dict(message=v[0],seconds=int(v[1])) if k=='timers' else v[0]
    if i>=0:self.cfg[k][i]=val
    else:self.cfg[k].append(val)
  except Exception:return self.log('Invalid automation settings')
  self.due.clear(); self.save(); self.bot_refresh()
 def bot_delete(self,k):
  i=self.bot_tables[k].currentRow()
  if i>=0:
   self.cfg[k].pop(list(self.cfg[k])[i] if k=='commands' else i); self.due.clear(); self.save(); self.bot_refresh()
 def build_alerts(self):
  self.designer=Designer(self); self.stack.addWidget(self.designer.page()); self.alert_timer=QTimer(self); self.alert_timer.timeout.connect(self.designer.tick); self.alert_timer.start(50)
 def build_connection(self):
  p=QWidget(); l=QFormLayout(p); self.fields={}
  for k in ('channel','username','client_id','token'):
   w=QLineEdit(self.cfg.get(k,'') if k!='token' else ''); self.fields[k]=Field(w); l.addRow(k,w)
   if k=='token':w.setEchoMode(QLineEdit.Password)
  for t,f in [('Login with Twitch',lambda:self.authorize('device')),('Use saved login',lambda:self.authorize('saved')),('Manual token',lambda:self.authorize('manual')),('Disconnect',self.disconnect),('Forget login',self.forget)]:l.addRow(self.button(t,f))
  self.stack.addWidget(p)
 def authorize(self,mode):
  import auth
  if self.auth_busy or (self.thread and self.thread.is_alive()):return
  client=self.fields['client_id'].get().strip(); token=self.fields['token'].get().strip().removeprefix('oauth:'); self.cfg['client_id']=client; self.save(); self.auth_busy=True; self.auth_stop.clear()
  def task():
   try:
    if mode=='device':tokens,info=auth.device_login(client,lambda u,c:self.events.put(('device',(u,c))),self.auth_stop)
    elif mode=='saved':tokens,info=auth.renew(client,auth.load(client))
    else:tokens={'access_token':token}; info=auth.validate(token,client)
    if not self.auth_stop.is_set():self.events.put(('authorized',(tokens['access_token'],info)))
   except Exception as e:self.events.put(('log','Authentication failed: '+str(e)))
   finally:self.events.put(('auth_done',None))
  threading.Thread(target=task,daemon=True).start()
 def disconnect(self):
  self.channel_session=None; self.follows.close(); self.auth_stop.set(); self.stop.set(); self.connected=False
  if self.sock:
   try:self.sock.shutdown(2)
   except OSError:pass
 def forget(self):
  import auth
  self.disconnect()
  if self.auth_busy:return self.log('Authorization canceled; retry forget when finished.')
  try:auth.forget(self.fields['client_id'].get()); self.log('Saved login removed')
  except Exception:self.log('Could not remove saved login')
 def build_appearance(self):
  p=QWidget(); l=QFormLayout(p); theme=self.combo(['Dark','Midnight','AMOLED','Twitch','Light'],self.cfg['theme']); font=QSpinBox(); font.setRange(9,20); font.setValue(self.cfg['font']); l.addRow('Theme',theme); l.addRow('Font size',font)
  def color():
   c=QColorDialog.getColor(QColor(self.cfg['accent']),self)
   if c.isValid():self.set_cfg('accent',c.name()); self.style_ui()
  def apply():self.cfg.update(theme=theme.currentText(),font=font.value()); self.save(); self.style_ui()
  l.addRow(self.button('Accent color',color)); l.addRow(self.button('Apply',apply)); l.addRow(self.button('Save workspace',self.save_workspace)); self.stack.addWidget(p)
 def save_workspace(self):self.data['qt_layout_v14']=bytes(self.saveState().toBase64()).decode(); self.save()
 def open_performance(self):
  if not hasattr(self,'performance') or not self.performance.isVisible():self.performance=Performance(self)
  self.performance.show(); self.performance.raise_()
 def plugin_chat(self,line):
  m=re.match(r'(?:@([^ ]+) )?:([^! ]+)!\S+ PRIVMSG #\S+ :(.*)',line)
  if not m:return
  tags,user,msg=m.groups(); tags=dict(x.split("=",1) for x in (tags or "").split(";") if "=" in x); badges={x.split("/")[0] for x in tags.get("badges","").split(",")}
  blocked=self.cfg["moderation"] and not badges.intersection({"moderator","broadcaster"}) and any(x.casefold() in msg.casefold() for x in self.cfg["banned"])
  self.plugins.dispatch("chat",dict(user=user,message=msg,badges=sorted(badges),self=user.lower()==self.cfg["username"],blocked=blocked,builtin=msg.split(" ",1)[0].lower() in self.cfg["commands"]))
 def tick(self):
  import webbrowser
  for _ in range(100):
   try:k,v=self.events.get_nowait()
   except queue.Empty:break
   if k=='device':u,c=v; self.log('Authorization code: '+c); threading.Thread(target=webbrowser.open,args=(u,),daemon=True).start()
   elif k=='authorized' and not self.auth_stop.is_set():
    token,info=v; user=info['login']; channel=self.fields['channel'].get().strip().lower().lstrip('#') or user
    if not re.fullmatch(r'[a-z0-9_]+',channel):self.log('Invalid channel'); continue
    self.channel_session=(token,info); self.cfg.update(channel=channel,username=user); self.fields['channel'].set(channel); self.fields['username'].set(user); self.fields['token'].set(''); self.save(); self.stop.clear(); self.thread=threading.Thread(target=self.worker,args=(user,channel,token),daemon=True); self.thread.start(); self.follows.start(token,info,channel)
   elif k=='auth_done':self.auth_busy=False
   elif k=='chat':self.handle(v); self.chatter.receive(v); self.loyalty.receive(v); self.plugin_chat(v)
   elif k=='alert_notice':self.alerts.notice(v)
   elif k=='follow':self.alerts.push('Follow',v)
   elif k in ('online','offline'):self.connected=k=='online'; self.due.clear(); self.log(v)
   else:self.log(v)
   if k in ('follow','alert_notice','online','offline'):self.plugins.dispatch(k,v)
  if self.connected:
   self.chatter.tick(); self.loyalty.tick()
   now=time.monotonic()
   for i,t in enumerate(self.cfg['timers']):
    self.due.setdefault(i,now+t['seconds'])
    if now>=self.due[i] and self.send(t['message']):self.due[i]=now+t['seconds']
  try:error=self.capture.errors.get_nowait(); self.log(error); self.replay.stop(); self.stop_record(); self.live.close(); self.capture.close(); self.active=False; self.preview.clear(); self.preview.setText('Capture failed — see chat log')
  except queue.Empty:pass
  try:
   f=self.capture.frames.get_nowait()
   if self.active:
    h,w=f.shape[:2]; self.last_image=QImage(f.data,w,h,f.strides[0],QImage.Format_BGR888).copy(); self.preview.setPixmap(QPixmap.fromImage(self.last_image).scaled(self.preview.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
  except queue.Empty:pass
  try:
   f=self.capture.preview_frames.get_nowait()
   if self.active and self.studio_mode:
    h,w=f.shape[:2]; image=QImage(f.data,w,h,f.strides[0],QImage.Format_BGR888).copy(); self.draft.setPixmap(QPixmap.fromImage(image).scaled(self.draft.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
  except queue.Empty:pass
  for n,m in self.meters.items():
   m.setValue(int(self.mixer.levels[n]*100)); m.setFormat('CLIP — %p%' if self.mixer.active and self.mixer.filters[n].clipped else '%p%')
  running=bool(self.live.thread and self.live.thread.is_alive()); elapsed=int(time.monotonic()-self.live.started) if running and self.live.started else 0
  self.stats.setText(f'  {elapsed//3600:02}:{elapsed//60%60:02}:{elapsed%60:02}  |  {self.capture.render_fps if self.active else 0:.1f}/{self.params[2]} FPS  |  Dropped {self.live.dropped}')
  self.controls['Preview / stop'].setText('Stop preview' if self.active else 'Start preview'); self.controls['Record / stop'].setText('Stop recording' if self.recording else 'Record'); self.controls['Record / stop'].setEnabled(self.recording or (self.active and not running and not self.finalizing)); self.controls['Go live'].setEnabled(self.active and not running and not self.recording and not self.finalizing); self.controls['Stop stream'].setEnabled(running)
  self.state.setText(('Chat connected' if self.connected else 'Chat offline')+'  |  '+('Recording' if self.recording else 'Finalizing' if self.finalizing else self.live.state))
 def closeEvent(self,e):
  if self.recording:self.stop_record()
  if self.finalizing:self.log('Wait for recording finalization before closing.'); e.ignore(); return
  self.plugins.close(); self.replay.stop(); self.browsers.close(); self.save_workspace(); self.disconnect(); self.live.close(); self.capture.close(); self.loyalty.db.close(); e.accept()
if __name__=='__main__':
 app=QApplication([]); w=Window(); w.show(); app.exec()
