from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QPainter,QPen,QColor
from PySide6.QtWidgets import QLabel
from transform import transform

class Canvas(QLabel):
    def __init__(self, owner, draft=False):
        super().__init__('Preview offline'); self.owner=owner; self.draft=draft; self.gesture=None
        self.setFocusPolicy(Qt.StrongFocus)
    def editable(self): return self.owner.active and self.draft==self.owner.studio_mode
    def area(self):
        p=self.pixmap()
        if not p or p.isNull(): return QRectF()
        return QRectF((self.width()-p.width())/2,(self.height()-p.height())/2,p.width(),p.height())
    def selected(self):
        i=self.owner.sources.currentRow(); items=self.owner.items()
        return items[i] if 0<=i<len(items) and items[i]['visible'] else None
    def bounds(self,s,a): return QRectF(a.x()+s['x']*a.width(),a.y()+s['y']*a.height(),s['w']*a.width(),s['h']*a.height())
    def handles(self,r): return {'lt':r.topLeft(),'rt':r.topRight(),'lb':r.bottomLeft(),'rb':r.bottomRight()}
    def paintEvent(self,e):
        super().paintEvent(e)
        if not self.editable():return
        a=self.area(); s=self.selected()
        if a.isEmpty() or s is None:return
        p=QPainter(self); p.setClipRect(a); r=self.bounds(s,a); p.setPen(QPen(QColor('#a78bfa' if not s['locked'] else '#888888'),2)); p.drawRect(r)
        if not s['locked']:
            p.setBrush(QColor('#ffffff'))
            for pt in self.handles(r).values():p.drawRect(QRectF(pt.x()-4,pt.y()-4,8,8))
        if self.gesture:
            p.setPen(QPen(QColor("#60a5fa"),1,Qt.DashLine))
            if abs(r.center().x()-a.center().x())<2:p.drawLine(QPointF(a.center().x(),a.top()),QPointF(a.center().x(),a.bottom()))
            if abs(r.center().y()-a.center().y())<2:p.drawLine(QPointF(a.left(),a.center().y()),QPointF(a.right(),a.center().y()))
        p.end()
    def mousePressEvent(self,e):
        if not self.editable() or e.button()!=Qt.LeftButton:return super().mousePressEvent(e)
        a=self.area(); pt=e.position(); s=self.selected(); mode='move'
        if a.isEmpty():return
        if s and not s['locked']:
            for k,v in self.handles(self.bounds(s,a)).items():
                if abs(pt.x()-v.x())<=9 and abs(pt.y()-v.y())<=9:mode=k;break
        if mode=='move':
            for i in reversed(range(len(self.owner.items()))):
                item=self.owner.items()[i]
                if item['visible'] and self.bounds(item,a).contains(pt):self.owner.sources.setCurrentRow(i);s=item;break
            else:return
        if s is None or s['locked']:return
        self.owner.checkpoint(); self.setFocus(); self.gesture=(s,tuple(s[k] for k in ('x','y','w','h')),pt,a,mode); self.update()
    def mouseMoveEvent(self,e):
        if not self.gesture or not self.editable():return
        s,start,pt,a,mode=self.gesture
        if s is not self.selected() or s['locked']:self.gesture=None;return
        d=e.position()-pt; vals=transform(start,d.x()/a.width(),d.y()/a.height(),mode,not bool(e.modifiers()&Qt.AltModifier));s.update(zip(('x','y','w','h'),vals));self.owner.sync_scene();self.update()
    def mouseReleaseEvent(self,e):
        if self.gesture:self.gesture=None;self.owner.save();self.update()
    def keyPressEvent(self,e):
        s=self.selected(); a=self.area(); moves={Qt.Key_Left:(-1,0),Qt.Key_Right:(1,0),Qt.Key_Up:(0,-1),Qt.Key_Down:(0,1)}
        if not self.editable() or not s or s['locked'] or a.isEmpty() or e.key() not in moves:return super().keyPressEvent(e)
        dx,dy=moves[e.key()]; step=10 if e.modifiers()&Qt.ShiftModifier else 1; w,h,_=self.owner.params
        self.owner.checkpoint(); s.update(zip(('x','y','w','h'),transform(tuple(s[k] for k in ('x','y','w','h')),dx*step/w,dy*step/h,snap=False)));self.owner.sync_scene();self.owner.save();self.update()
