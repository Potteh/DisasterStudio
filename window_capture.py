"""Windows GDI window capture. Never falls back to desktop capture."""
import ctypes as C
from ctypes import wintypes as W
import sys
import numpy as np


def api():
    if sys.platform != 'win32': raise RuntimeError('Window capture requires Windows')
    return C.windll.user32, C.windll.gdi32


def windows():
    u,_=api(); result=[]
    callback=C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)
    @callback
    def visit(hwnd,_):
        if u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            buf=C.create_unicode_buffer(u.GetWindowTextLengthW(hwnd)+1)
            u.GetWindowTextW(hwnd,buf,len(buf))
            if buf.value and not buf.value.startswith('Disaster Studio'):
                result.append((int(hwnd),buf.value))
        return True
    u.EnumWindows(visit,0)
    return sorted(result,key=lambda x:x[1].casefold())


class BitmapInfo(C.Structure):
    _fields_=[('size',W.DWORD),('width',W.LONG),('height',W.LONG),('planes',W.WORD),('bits',W.WORD),('compression',W.DWORD),('image_size',W.DWORD),('xp',W.LONG),('yp',W.LONG),('used',W.DWORD),('important',W.DWORD)]


def grab(hwnd):
    u,g=api(); hwnd=W.HWND(hwnd)
    if not u.IsWindow(hwnd) or u.IsIconic(hwnd): return None
    rect=W.RECT()
    if not u.GetClientRect(hwnd,C.byref(rect)): return None
    w,h=rect.right,rect.bottom
    if not (0<w<=8192 and 0<h<=8192): return None
    for fn,args in [(u.GetDC,[W.HWND]),(g.CreateCompatibleDC,[W.HDC]),(g.CreateCompatibleBitmap,[W.HDC,C.c_int,C.c_int]),(g.SelectObject,[W.HDC,W.HANDLE])]:
        fn.argtypes=args; fn.restype=W.HANDLE
    u.ReleaseDC.argtypes=[W.HWND,W.HDC]; g.DeleteDC.argtypes=[W.HDC]; g.DeleteObject.argtypes=[W.HANDLE]
    u.PrintWindow.argtypes=[W.HWND,W.HDC,W.UINT]
    g.GetDIBits.argtypes=[W.HDC,W.HANDLE,W.UINT,W.UINT,C.c_void_p,C.c_void_p,W.UINT]
    dc=u.GetDC(hwnd)
    if not dc:return None
    mem=bmp=old=None
    try:
        mem=g.CreateCompatibleDC(dc); bmp=g.CreateCompatibleBitmap(dc,w,h)
        if not mem or not bmp:return None
        old=g.SelectObject(mem,bmp)
        if not old:return None
        if not u.PrintWindow(hwnd,mem,3):return None
        g.SelectObject(mem,old); old=None
        info=BitmapInfo(C.sizeof(BitmapInfo),w,-h,1,32,0,0,0,0,0,0)
        buf=np.empty((h,w,4),dtype=np.uint8)
        if g.GetDIBits(mem,bmp,0,h,buf.ctypes.data,C.byref(info),0)!=h:return None
        return buf[:,:,:3].copy()
    finally:
        if old:g.SelectObject(mem,old)
        if bmp:g.DeleteObject(bmp)
        if mem:g.DeleteDC(mem)
        u.ReleaseDC(hwnd,dc)
