from PySide6.QtCore import QUrl, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtGui import QImage
import numpy as np

class Browsers:
    # All Qt operations run on the GUI thread. Published arrays are immutable snapshots.
    def __init__(self, composer):
        self.composer=composer; self.views={}
    def update(self, items, params):
        w,h,_=params; wanted={}
        for item in items:
            if item['kind']=='Browser' and item['visible']:
                wanted[item['value']]=(max(2,int(w*item['w'])),max(2,int(h*item['h'])))
        for url in list(self.views):
            if url not in wanted:
                self.views.pop(url).deleteLater()
        frames={}
        for url,size in wanted.items():
            if url not in self.views:
                view=QWebEngineView(); view.setAttribute(Qt.WA_DontShowOnScreen); view.page().setBackgroundColor(Qt.transparent); view.resize(*size); view.show(); view.load(QUrl(url)); self.views[url]=view
            view=self.views[url]
            if (view.width(),view.height())!=size:view.resize(*size)
            image=view.grab().toImage().convertToFormat(QImage.Format_RGBA8888)
            if not image.isNull():
                a=np.frombuffer(image.bits(),dtype=np.uint8).reshape(image.height(),image.bytesPerLine())[:,:image.width()*4].reshape(image.height(),image.width(),4)
                frames[url]=a[:,:,[2,1,0,3]].copy()
        self.composer.browser_frames=frames
    def close(self):self.update([], (1,1,1))
