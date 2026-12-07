"""Local performance sampling; no stream credentials are collected."""
import time
import os
import psutil
from PySide6.QtWidgets import QDialog, QFormLayout, QLabel
from PySide6.QtCore import QTimer

class Performance(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app=app; self.setWindowTitle('Stream performance'); self.resize(490,390)
        self.process=psutil.Process(); self.process.cpu_percent(); psutil.cpu_percent()
        layout=QFormLayout(self); self.labels={}
        for name in ('System CPU','Studio CPU (one core = 100%)','Studio memory','System memory','Render FPS','Render time','Encoder FPS','Encoder speed','Encoder bitrate','Replaced stream queue frames','Repeated output frames','Broadcast uptime','Recording size','Connection state','Warnings'):
            label=QLabel('—'); label.setWordWrap(True); layout.addRow(name,label); self.labels[name]=label
        self.timer=QTimer(self); self.timer.timeout.connect(self.sample); self.timer.start(1000); self.sample()
    def sample(self):
        a=self.app; c=a.capture; l=a.live; p=l.metrics.copy(); running=bool(l.thread and l.thread.is_alive()); cpu=psutil.cpu_percent(); mem=psutil.virtual_memory().percent
        elapsed=int(time.monotonic()-l.started) if running and l.started else 0
        path=l.record_path if running else None
        if a.recording or a.finalizing:path=getattr(a,'video_path',None) if getattr(a,'temp',None) else getattr(a,'target',None)
        try:size=f'{os.path.getsize(path)/1048576:.1f} MiB' if path else '—'
        except OSError:size='Waiting for file'
        warnings=[]
        if cpu>=90:warnings.append('High system CPU')
        if mem>=90:warnings.append('High memory usage')
        if a.active and c.render_fps and c.render_fps<a.params[2]*.85:warnings.append('Rendering below target')
        if running and l.started and p.get('speed','N/A')!='N/A':
            try:
                if float(p['speed'].rstrip('x'))<.85:warnings.append('Encoder below real time')
            except ValueError:pass
        values=[f'{cpu:.1f}%',f'{self.process.cpu_percent():.1f}%',f'{self.process.memory_info().rss/1048576:.1f} MiB',f'{mem:.1f}%',f'{c.render_fps:.1f} / {a.params[2]}' if a.active else '—',f'{c.render_ms:.1f} ms' if a.active else '—',p.get('fps','—') if running else '—',p.get('speed','—') if running else '—',p.get('bitrate','—') if running else '—',str(l.dropped),str(l.repeated),f'{elapsed//3600:02}:{elapsed//60%60:02}:{elapsed%60:02}',size,l.state,'; '.join(warnings) or 'No current warnings']
        for label,value in zip(self.labels.values(),values):label.setText(value)
    def closeEvent(self,event):
        self.timer.stop(); super().closeEvent(event)
