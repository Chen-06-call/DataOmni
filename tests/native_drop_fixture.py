"""Offline IDataObject fixture for real Windows IDropTarget callbacks (CF_HDROP)."""
import ctypes as C
from ctypes import wintypes as W


class FileDataObject:
    def __init__(self,target,paths):
        self.target=target;self.paths=paths
        self.kernel=C.WinDLL('kernel32')
        self.kernel.GlobalAlloc.argtypes=[W.UINT,C.c_size_t];self.kernel.GlobalAlloc.restype=C.c_void_p
        self.kernel.GlobalLock.argtypes=[C.c_void_p];self.kernel.GlobalLock.restype=C.c_void_p
        self.kernel.GlobalUnlock.argtypes=[C.c_void_p]
        PTR=C.c_void_p; HRESULT=C.c_long
        Query=C.WINFUNCTYPE(HRESULT,PTR,PTR,PTR)
        Ref=C.WINFUNCTYPE(W.ULONG,PTR)
        Get=C.WINFUNCTYPE(HRESULT,PTR,C.POINTER(target.FORMATETC),C.POINTER(target.STGMEDIUM))
        Check=C.WINFUNCTYPE(HRESULT,PTR,C.POINTER(target.FORMATETC))
        def query(this,iid,out):return -2147467262
        def ref(this):return 1
        def check(this,fmt):return 0 if fmt.contents.format==15 and fmt.contents.medium & 1 else -2147221404
        def get(this,fmt,medium):
            if check(this,fmt)!=0:return -2147221404
            # DROPFILES: pFiles=20, point=(0,0), fNC=0, fWide=1.
            import struct
            payload=struct.pack('<IiiII',20,0,0,0,1)+ ('\0'.join(map(str,paths))+'\0\0').encode('utf-16-le')
            handle=self.kernel.GlobalAlloc(0x42,len(payload));address=self.kernel.GlobalLock(handle)
            C.memmove(address,payload,len(payload));self.kernel.GlobalUnlock(handle)
            medium.contents.medium=1;medium.contents.handle=handle;medium.contents.release=None
            return 0
        self.callbacks=[Query(query),Ref(ref),Ref(ref),Get(get),Query(query),Check(check)]
        self.vtable=(PTR*6)(*[C.cast(cb,PTR).value for cb in self.callbacks])
        class Object(C.Structure):_fields_=[('vtable',C.POINTER(PTR))]
        self.object=Object(C.cast(self.vtable,C.POINTER(PTR)))
        self.pointer=C.cast(C.pointer(self.object),PTR)

    def enter(self):
        point_type=self.target.callbacks[3]._argtypes_[3]
        effect=W.DWORD()
        self.target.callbacks[3](C.byref(self.target.target),self.pointer,0,point_type(0,0),C.byref(effect))
        return effect.value

    def drop(self):
        point_type=self.target.callbacks[6]._argtypes_[3]
        effect=W.DWORD()
        self.target.callbacks[6](C.byref(self.target.target),self.pointer,0,point_type(0,0),C.byref(effect))
        return effect.value

    def leave(self):self.target.callbacks[5](C.byref(self.target.target))
