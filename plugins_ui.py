import json
from PySide6.QtWidgets import QInputDialog, QMessageBox, QComboBox, QLabel
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl

def manage_plugins(w):
    p=w.plugins; d,l=w.form('Trusted local plugins'); l.addRow(QLabel('Plugins execute Python with your account permissions. Only enable trusted files.'))
    names=p.available(); box=QComboBox(); box.addItems(names); l.addRow('Plugin',box)
    status=QLabel(); l.addRow(status)
    def refresh():
        n=box.currentText(); status.setText('Running' if n in p.active else p.errors.get(n,'Disabled'))
    def enable():
        n=box.currentText()
        if not n:return
        if QMessageBox.question(d,'Trust plugin?',f'Allow {n}.py to execute unrestricted Python code?')!=QMessageBox.Yes:return
        p.load(n)
        if n in p.active and n not in p.config.setdefault('enabled',[]):p.config['enabled'].append(n)
        w.save(); refresh()
    def disable():
        n=box.currentText(); p.unload(n); p.config['enabled']=[x for x in p.config.get('enabled',[]) if x!=n]; w.save(); refresh()
    def settings():
        n=box.currentText()
        if not n:return
        old=p.config.setdefault('settings',{}).get(n,{})
        value,ok=QInputDialog.getMultiLineText(d,'Plugin settings','JSON object (restart plugin to apply)',json.dumps(old,indent=2))
        if not ok:return
        try:
            obj=json.loads(value)
            if not isinstance(obj,dict):raise ValueError('Expected JSON object')
        except ValueError as exc: QMessageBox.warning(d,'Invalid settings',str(exc)); return
        p.config['settings'][n]=obj; w.save()
    box.currentTextChanged.connect(refresh); refresh()
    for label,fn in [('Open plugin folder',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(p.folder)))),('Enable trusted plugin',enable),('Disable',disable),('Edit JSON settings',settings)]:l.addRow(w.button(label,fn))
    d.exec()
