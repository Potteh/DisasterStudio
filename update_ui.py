import threading, queue, webbrowser
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog,QVBoxLayout,QLabel,QLineEdit,QPushButton
from updater import VERSION,check

def open_updates(app):
    d=QDialog(app); d.setWindowTitle('Disaster Studio updates'); layout=QVBoxLayout(d)
    layout.addWidget(QLabel('Installed version: '+VERSION)); field=QLineEdit(app.cfg.get('update_manifest','')); field.setPlaceholderText('HTTPS release manifest URL'); layout.addWidget(field)
    status=QLabel('Configure your trusted release feed.'); status.setWordWrap(True); layout.addWidget(status)
    run=QPushButton('Check for updates'); layout.addWidget(run); download=QPushButton('Open installer download'); download.setEnabled(False); layout.addWidget(download)
    results=queue.Queue(); link=[]; timer=QTimer(d)
    def start():
        url=field.text().strip(); app.cfg['update_manifest']=url; app.save(); run.setEnabled(False); download.setEnabled(False); link.clear(); status.setText('Checking…')
        def worker():
            try: results.put((True,check(url)))
            except Exception as e: results.put((False,str(e)))
        threading.Thread(target=worker,daemon=True).start(); timer.start(100)
    def poll():
        try: ok,value=results.get_nowait()
        except queue.Empty:return
        timer.stop(); run.setEnabled(True)
        if not ok:status.setText('Update check failed: '+value); return
        latest,url,new=value; status.setText('Available version: '+latest if new else 'You are up to date.')
        if new:link.append(url); download.setEnabled(True)
    run.clicked.connect(start); timer.timeout.connect(poll); download.clicked.connect(lambda: webbrowser.open(link[0]) if link else None); d.exec()
