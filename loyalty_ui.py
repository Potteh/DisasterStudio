from PySide6.QtWidgets import *
import re

def loyalty_settings(app):
 d,l=app.form('Loyalty & rewards'); cfg=app.loyalty.cfg; enabled=QCheckBox('Enable loyalty'); enabled.setChecked(cfg.get('enabled',False)); l.addRow(enabled); currency=QLineEdit(cfg.get('currency','Disaster Coins')); l.addRow('Currency',currency); fields={}
 for key,label,default,minimum,maximum in [('rate','Points per interval',10,1,10000),('interval','Seconds between chat awards',300,10,86400),('subscriber','Subscriber bonus',5,0,10000),('vip','VIP bonus',5,0,10000),('moderator','Moderator bonus',5,0,10000)]:
  w=QSpinBox(); w.setRange(minimum,maximum); w.setValue(cfg.get(key,default)); fields[key]=w; l.addRow(label,w)
 reward=cfg.get('reward',{}); name=QLineEdit(reward.get('name','sound')); l.addRow('Reward name (!redeem name)',name); cost=QSpinBox(); cost.setRange(1,1000000); cost.setValue(reward.get('cost',100)); l.addRow('Reward cost',cost); sound=QLineEdit(reward.get('sound','')); l.addRow('Reward sound',sound); l.addRow(app.button('Browse sound',lambda:sound.setText(QFileDialog.getOpenFileName(d,'Sound','','Audio (*.mp3 *.wav)')[0] or sound.text())))
 table=QTableWidget(0,2); table.setHorizontalHeaderLabels(['Viewer','Balance']); table.setEditTriggers(QAbstractItemView.NoEditTriggers); l.addRow(table); user=QLineEdit(); l.addRow('Viewer login',user); amount=QSpinBox(); amount.setRange(-1000000,1000000); l.addRow('Adjustment (+/-)',amount)
 def refresh():
  rows=app.loyalty.top(app.cfg['channel'].lower()); table.setRowCount(len(rows))
  for i,row in enumerate(rows):
   for j,v in enumerate(row):table.setItem(i,j,QTableWidgetItem(str(v)))
 def adjust():
  u=user.text().strip().lower(); c=app.cfg['channel'].lower()
  if not c or not re.fullmatch('[a-z0-9_]{1,25}',u):QMessageBox.warning(d,'Loyalty','Set a channel and valid viewer login.'); return
  app.loyalty.adjust(c,u,amount.value()); refresh()
 def save():
  cfg.update(enabled=enabled.isChecked(),currency=currency.text().strip() or 'Disaster Coins',**{k:w.value() for k,w in fields.items()}); cfg['reward']=dict(name=name.text().strip() or 'sound',cost=cost.value(),sound=sound.text()); app.save(); d.accept()
 l.addRow(app.button('Adjust balance',adjust)); l.addRow(app.button('Refresh leaderboard',refresh)); l.addRow(app.button('Save settings',save)); refresh(); d.exec()
