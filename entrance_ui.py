import re
from PySide6.QtWidgets import *

def entrance_settings(app):
 d,l=app.form('Personalized entrance alerts')
 rules=app.chatter.cfg.setdefault('entrances',{})
 keys=QComboBox(); keys.setEditable(True); keys.addItems(sorted(set(rules)|{'role:moderator','role:vip','role:subscriber'})); l.addRow('Rule (user:login or role:name)',keys)
 enabled=QCheckBox('Enable personalized entrance'); l.addRow(enabled)
 msg=QLineEdit(); l.addRow('Chat welcome ({user}, {channel})',msg)
 delay=QSpinBox(); delay.setRange(0,600); l.addRow('Delay (seconds)',delay)
 sound=QLineEdit(); l.addRow('Sound path',sound)
 browse=QPushButton('Browse MP3 / WAV'); browse.clicked.connect(lambda:sound.setText(QFileDialog.getOpenFileName(d,'Choose sound','','Audio (*.mp3 *.wav)')[0] or sound.text())); l.addRow(browse)
 volume=QSpinBox(); volume.setRange(0,100); l.addRow('Volume (%)',volume)
 overlay=QLineEdit(); l.addRow('Overlay text ({user})',overlay)
 def load():
  r=rules.get(keys.currentText().strip().lower(),{}); a=r.get('alert',{}); enabled.setChecked(r.get('enabled',False)); msg.setText(r.get('message','Welcome back, {user}!')); delay.setValue(r.get('delay',0)); sound.setText(a.get('sound','')); volume.setValue(a.get('volume',70)); overlay.setText(a.get('message','{user} has arrived!'))
 def save():
  key=keys.currentText().strip().lower()
  if not (re.fullmatch(r'user:[a-z0-9_]{1,25}',key) or key in ('role:moderator','role:vip','role:subscriber')):
   QMessageBox.warning(d,'Entrance','Use user:twitchlogin or a listed role.'); return False
  rules[key]=dict(enabled=enabled.isChecked(),message=msg.text(),delay=delay.value(),alert=dict(enabled=True,sound=sound.text(),volume=volume.value(),message=overlay.text())); app.save()
  if keys.findText(key)<0:keys.addItem(key)
  return True
 def test():
  if save():app.alerts.push('Entrance','SampleViewer',rules[keys.currentText().strip().lower()]['alert'])
 def delete():
  key=keys.currentText().strip().lower(); rules.pop(key,None); app.save(); load()
 keys.currentTextChanged.connect(load); load()
 for label,fn in [('Save rule',save),('Save and test',test),('Delete rule',delete),('Close',d.accept)]:
  b=QPushButton(label); b.clicked.connect(fn); l.addRow(b)
 l.addRow(QLabel('Priority: individual viewer, moderator, VIP, subscriber, then default chatter. Save before switching rules.'))
 d.exec()
