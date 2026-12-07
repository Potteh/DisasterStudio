import time, math, copy, os
from PIL import Image, ImageDraw, ImageFont, ImageSequence
import numpy as np
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput
from PySide6.QtWidgets import *
KINDS=['Follow','Subscription','Gift subscription','Raid','Bits','New chatter','Returning chatter']
DEFAULT=dict(enabled=True,duration=5,position='Top',accent='#9146ff',color='#ffffff',message='{user}',image='',sound='',volume=70,animation='Fade',width=65,height=25,font=36,x=50,y=10)
def profile(cfg,kind):
 p=dict(DEFAULT); p.update({k:cfg[k] for k in DEFAULT if k in cfg}); p.update(cfg.get('profiles',{}).get(kind,{})); return p
class Designer:
 def __init__(self,app):
  self.app=app; self.player=QMediaPlayer(app); self.output=QAudioOutput(app); self.player.setAudioOutput(self.output); self.last=None
 def tick(self):
  with self.app.alerts.lock: current=self.app.alerts.current
  if current is self.last:return
  self.last=current; self.player.stop(); self.app.mixer.stop_alert()
  if current:
   p=current[3]; path=p['sound']
   if os.path.isfile(path):
    mixer=self.app.mixer; cfg=mixer.settings['alerts']
    if mixer.active:mixer.play_alert(path,p['volume']/100,p['duration'])
    if not cfg['mute'] and (not mixer.active or (cfg['monitor'] and not self.app.opts['desktop'])):
     self.output.setVolume(min(1,p['volume']/100*cfg['gain'])); self.player.setSource(QUrl.fromLocalFile(os.path.abspath(path))); self.player.play()
 def page(self):
  p=QWidget(); outer=QVBoxLayout(p); scroll=QScrollArea(); scroll.setWidgetResizable(True); outer.addWidget(scroll); body=QWidget(); scroll.setWidget(body); l=QFormLayout(body); cfg=self.app.alerts.cfg
  master=QCheckBox('Enable all alerts'); master.setChecked(cfg['enabled']); l.addRow(master)
  kind=QComboBox(); kind.addItems(KINDS); l.addRow('Alert type',kind); fields={}
  for key,label in [('enabled','Enable this alert'),('message','Message ({user}, {kind})'),('image','Image / GIF'),('sound','Sound (MP3 / WAV)'),('accent','Accent color'),('color','Text color'),('duration','Duration (seconds)'),('volume','Sound volume (%)'),('width','Width (%)'),('height','Height (%)'),('font','Font size at 720p'),('x','Horizontal position (%)'),('y','Vertical position (%)'),('animation','Animation')]:
   if key=='enabled':w=QCheckBox()
   elif key=='animation':w=QComboBox(); w.addItems(['None','Fade','Slide','Bounce','Zoom'])
   elif key in ['duration','volume','width','height','font','x','y']:
    w=QSpinBox(); w.setRange(*({'duration':(1,20),'width':(10,100),'height':(10,100),'font':(12,100)}.get(key,(0,100))))
   else:w=QLineEdit()
   fields[key]=w
   if key in ['image','sound']:
    row=QWidget(); r=QHBoxLayout(row); r.setContentsMargins(0,0,0,0); r.addWidget(w); b=QPushButton('Browse'); r.addWidget(b); b.clicked.connect(lambda _,w=w,key=key:w.setText(QFileDialog.getOpenFileName(p,'Choose media','','Images (*.png *.jpg *.jpeg *.gif *.webp)' if key=='image' else 'Audio (*.mp3 *.wav)')[0] or w.text())); l.addRow(label,row)
   else:l.addRow(label,w)
  def load():
   d=profile(cfg,kind.currentText())
   for k,w in fields.items():
    if isinstance(w,QCheckBox):w.setChecked(d[k])
    elif isinstance(w,QComboBox):w.setCurrentText(d[k])
    elif isinstance(w,QSpinBox):w.setValue(int(d[k]))
    else:w.setText(d[k])
  def save():
   import re
   d={k:(w.isChecked() if isinstance(w,QCheckBox) else w.currentText() if isinstance(w,QComboBox) else w.value() if isinstance(w,QSpinBox) else w.text()) for k,w in fields.items()}
   if any(not re.fullmatch(r'#[0-9a-fA-F]{6}',d[k]) for k in ['accent','color']):QMessageBox.warning(p,'Alerts','Use #RRGGBB colors.'); return False
   with self.app.alerts.lock:cfg['enabled']=master.isChecked(); cfg.setdefault('profiles',{})[kind.currentText()]=d
   self.app.save(); return True
  kind.currentTextChanged.connect(load); load(); b=QPushButton('Save alert'); b.clicked.connect(save); l.addRow(b); b=QPushButton('Save and test'); b.clicked.connect(lambda: self.app.alerts.push(kind.currentText(),'SampleViewer') if save() else None); l.addRow(b); l.addRow(QLabel('Start preview to test. Sounds mix directly into active streams and recordings. Local monitoring is suppressed during desktop capture to avoid doubling. Save before switching alert types.')); return p

def render(engine,frame):
 with engine.lock:
  now=time.monotonic()
  if not engine.cfg['enabled']:engine.current=None; engine.pending.clear(); return frame
  if engine.current and now>=engine.current[2]:engine.current=None
  while not engine.current and engine.pending:
   item=engine.pending.popleft(); kind,user=item[:2]; p=profile(engine.cfg,kind); p.update(item[2] or {} if len(item)>2 else {})
   if p['enabled']:engine.current=(kind,user,now+p['duration'],p,now)
  current=engine.current
 if not current:return frame
 kind,user,end,p,start=current; elapsed=now-start; h,w=frame.shape[:2]; bw=max(1,int(w*p['width']/100)); bh=max(1,int(h*p['height']/100)); x=int((w-bw)*p['x']/100); y=int((h-bh)*p['y']/100); t=min(1,elapsed/.35,max(0,(end-now)/.35)); anim=p['animation']; overlay=Image.new('RGBA',(bw,bh),(25,22,30,235)); d=ImageDraw.Draw(overlay); d.rectangle((0,0,bw,max(2,h//150)),fill=p['accent']); path=p['image']; text_y=bh*.5
 if path:
  try:
   with Image.open(path) as im:
    n=getattr(im,'n_frames',1); im.seek(int(elapsed*1000/max(20,im.info.get('duration',100)))%n); pic=im.convert('RGBA'); pic.thumbnail((bw,int(bh*.55))); overlay.alpha_composite(pic,((bw-pic.width)//2,5)); text_y=bh*.78
  except (OSError,ValueError,EOFError):pass
 msg=p['message'].replace('{user}',user).replace('{kind}',kind); size=max(8,int(p['font']*h/720));
 try:font=ImageFont.truetype('arial.ttf',size)
 except OSError:font=ImageFont.load_default(size=size)
 d.text((bw/2,text_y),msg,font=font,fill=p['color'],anchor='mm')
 if anim=='Fade':overlay.putalpha(overlay.getchannel('A').point(lambda a:int(a*t)))
 elif anim=='Slide':x-=int((1-t)*(x+bw))
 elif anim=='Bounce':y-=int((1-t)*bh*.5*abs(math.cos(elapsed*15)))
 elif anim=='Zoom':s=max(.05,t); nw=max(1,int(bw*s)); nh=max(1,int(bh*s)); overlay=overlay.resize((nw,nh)); x+=(bw-nw)//2; y+=(bh-nh)//2
 base=Image.fromarray(frame[:,:,::-1]).convert('RGBA'); base.alpha_composite(overlay,(x,y)); return np.array(base.convert('RGB'))[:,:,::-1].copy()
