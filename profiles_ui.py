from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,QInputDialog,QFileDialog,QMessageBox

def manage(app):
    if app.active or app.recording or app.finalizing or (app.live.thread and app.live.thread.is_alive()):
        return app.log('Stop preview, stream and recording before switching profiles or collections.')
    d=QDialog(app); d.setWindowTitle('Profiles & scene collections'); layout=QVBoxLayout(d)
    store=app.collections
    for group,title in [('profiles','Streaming profiles'),('scenes','Scene collections')]:
        layout.addWidget(QLabel(title)); picker=QComboBox(); layout.addWidget(picker)
        def refresh(g=group,p=picker):
            p.clear(); p.addItems(store.names(g)); p.setCurrentText(store.active(g))
        refresh()
        def run(action,g=group,p=picker,r=refresh):
            try:
                name=p.currentText()
                if action=='Switch':
                    store.switch(g,name); app.opts=app.data.setdefault('qt_capture',dict(kind='Display',index=1,webcam=0,res='1280x720',fps=30,mic=True,desktop=False)); app.source_undo={}; app.source_redo={}; app.mode_button.setChecked(False); app.toggle_studio(); app.refresh_scenes()
                elif action in ('Duplicate','New','Rename','Import'):
                    new,ok=QInputDialog.getText(d,action,'Name')
                    if not ok:return
                    if action=='Rename':store.rename(g,name,new)
                    elif action=='Import':
                        path=QFileDialog.getOpenFileName(d,'Import collection','','JSON (*.json)')[0]
                        if not path:return
                        store.import_scenes(path,new)
                    else:store.create(g,new,duplicate=action=='Duplicate')
                elif action=='Delete':
                    if QMessageBox.question(d,'Delete',f'Delete {name}?')!=QMessageBox.Yes:return
                    store.delete(g,name)
                elif action=='Export':
                    path=QFileDialog.getSaveFileName(d,'Export collection','','JSON (*.json)')[0]
                    if not path:return
                    store.export_scenes(path if path.endswith('.json') else path+'.json',name)
                app.save(); r(); app.log(f'{g}: {action} completed')
            except Exception as e:QMessageBox.warning(d,'Profiles',str(e))
        row=QHBoxLayout(); layout.addLayout(row)
        for action in ['Switch','New','Duplicate','Rename','Delete']+(['Import','Export'] if group=='scenes' else []):
            b=QPushButton(action); b.clicked.connect(lambda checked=False,a=action,f=run:f(a)); row.addWidget(b)
    layout.addWidget(QLabel('Switch only while offline. Media files are referenced, not copied. Twitch login and chatbot settings are shared.'))
    d.exec()
