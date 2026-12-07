"""Optional DXGI DLL. Missing or failed native capture falls back to MSS."""
import ctypes as C
import sys
from pathlib import Path
import numpy as np

class NativeCapture:
    def __init__(self, monitor):
        root=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
        self.dll=C.CDLL(str(root/'ds_capture.dll'))
        self.dll.ds_open.argtypes=[C.c_long]*4
        self.dll.ds_open.restype=C.c_void_p
        self.dll.ds_read.argtypes=[C.c_void_p,C.c_void_p,C.c_size_t]
        self.dll.ds_read.restype=C.c_int
        self.dll.ds_close.argtypes=[C.c_void_p]
        self.dll.ds_close.restype=None
        x,y,w,h=(monitor[k] for k in ('left','top','width','height'))
        self.buffer=np.empty((h,w,4),dtype=np.uint8)
        self.handle=self.dll.ds_open(x,y,x+w,y+h)
        if not self.handle: raise RuntimeError('DXGI output unavailable')
        self.last=None
    def read(self):
        result=self.dll.ds_read(self.handle,self.buffer.ctypes.data,self.buffer.nbytes)
        if result<0: raise RuntimeError('DXGI capture lost')
        if result==1: self.last=self.buffer[:,:,:3].copy()
        return self.last
    def close(self):
        if self.handle: self.dll.ds_close(self.handle);self.handle=None
