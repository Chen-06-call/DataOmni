"""Windows OLE IDropTarget for Explorer file drag/hover, no additional package."""
from pathlib import Path
import sys


def validate_drop_paths(paths):
    paths = [Path(p) for p in paths]
    if not paths: raise ValueError('没有可导入的文件。')
    if any(not p.is_file() or p.suffix.lower() not in {'.csv','.xlsx','.xls'} for p in paths):
        raise ValueError('拖拽仅支持本地 CSV / XLSX / XLS 文件，请检查格式。')
    return paths


class FileDropTarget:
    def __init__(self, app):
        self.app = app; self.registered=False; self.initialized=False
        if sys.platform != 'win32': return
        import ctypes as C
        from ctypes import wintypes as W
        self.C=C; self.ole=C.OleDLL('ole32'); self.shell=C.WinDLL('shell32'); self.user=C.WinDLL('user32')
        self.ole.OleInitialize.argtypes=[C.c_void_p]; self.ole.OleInitialize.restype=C.c_long
        code=self.ole.OleInitialize(None)
        if code not in (0,1):
            app.status_var.set('当前宿主不支持 OLE 拖拽，请使用打开文件。'); return
        self.initialized=True
        class GUID(C.Structure): _fields_=[('a',W.DWORD),('b',W.WORD),('c',W.WORD),('d',C.c_ubyte*8)]
        class POINTL(C.Structure): _fields_=[('x',W.LONG),('y',W.LONG)]
        class FORMATETC(C.Structure): _fields_=[('format',W.WORD),('target',C.c_void_p),('aspect',W.DWORD),('index',W.LONG),('medium',W.DWORD)]
        class STGMEDIUM(C.Structure): _fields_=[('medium',W.DWORD),('handle',C.c_void_p),('release',C.c_void_p)]
        self.FORMATETC=FORMATETC; self.STGMEDIUM=STGMEDIUM
        HRESULT=C.c_long; PTR=C.c_void_p; EFFECT=C.POINTER(W.DWORD)
        Query=C.WINFUNCTYPE(HRESULT,PTR,C.POINTER(GUID),C.POINTER(PTR))
        Ref=C.WINFUNCTYPE(W.ULONG,PTR)
        Enter=C.WINFUNCTYPE(HRESULT,PTR,PTR,W.DWORD,POINTL,EFFECT)
        Over=C.WINFUNCTYPE(HRESULT,PTR,W.DWORD,POINTL,EFFECT)
        Leave=C.WINFUNCTYPE(HRESULT,PTR)
        class VTable(C.Structure): _fields_=[('query',Query),('add',Ref),('release',Ref),('enter',Enter),('over',Over),('leave',Leave),('drop',Enter)]
        class Target(C.Structure): _fields_=[('table',C.POINTER(VTable))]
        self.refs=1; self.accept=False; self.previous=''
        def query(this,guid,out):
            value=bytes(C.string_at(guid,16))
            if value in (bytes.fromhex('0000000000000000c000000000000046'),bytes.fromhex('2201000000000000c000000000000046')):
                out[0]=C.cast(C.pointer(self.target),PTR);self.refs+=1;return 0
            out[0]=None;return -2147467262
        def add(this): self.refs+=1;return self.refs
        def release(this): self.refs=max(0,self.refs-1);return self.refs
        def enter(this,data,keys,point,effect):
            try:
                self.previous=app.status_var.get()
                self.accept=self._has_files(data) and not app.busy
                app.status_var.set('释放以导入 CSV / Excel；多文件进入合并配置' if self.accept else '不支持此拖拽内容，或当前任务仍在处理')
                effect[0]=1 if self.accept else 0
            except Exception: effect[0]=0
            return 0
        def over(this,keys,point,effect): effect[0]=1 if self.accept and not app.busy else 0;return 0
        def leave(this):
            if not app.closed: app.status_var.set(self.previous)
            self.accept=False; return 0
        def drop(this,data,keys,point,effect):
            try:
                paths=self._files(data); effect[0]=1 if paths and not app.busy else 0
                if paths and not app.busy: app.root.after_idle(lambda:app.guard(lambda:app.import_dropped(paths)))
            except Exception as exc:
                effect[0]=0; message=str(exc);app.root.after_idle(lambda:app.error(ValueError(message)))
            self.accept=False; return 0
        self.callbacks=[Query(query),Ref(add),Ref(release),Enter(enter),Over(over),Leave(leave),Enter(drop)]
        self.vtable=VTable(*self.callbacks);self.target=Target(C.pointer(self.vtable))
        app.root.update_idletasks()
        self.user.GetParent.argtypes=[W.HWND];self.user.GetParent.restype=W.HWND
        self.hwnd=self.user.GetParent(app.root.winfo_id()) or app.root.winfo_id()
        self.ole.RegisterDragDrop.argtypes=[W.HWND,PTR];self.ole.RegisterDragDrop.restype=HRESULT
        self.ole.RevokeDragDrop.argtypes=[W.HWND]
        self.ole.ReleaseStgMedium.argtypes=[C.POINTER(STGMEDIUM)]
        self.shell.DragQueryFileW.argtypes=[PTR,W.UINT,W.LPWSTR,W.UINT];self.shell.DragQueryFileW.restype=W.UINT
        code=self.ole.RegisterDragDrop(self.hwnd,C.byref(self.target));self.registered=code==0
        if not self.registered: app.status_var.set('拖拽注册失败，请使用打开文件。')

    def _method(self,data,index,signature):
        C=self.C;table=C.cast(data,C.POINTER(C.POINTER(C.c_void_p))).contents
        return signature(table[index])

    def _has_files(self,data):
        C=self.C;fmt=self.FORMATETC(15,None,1,-1,1)
        fn=self._method(data,5,C.WINFUNCTYPE(C.c_long,C.c_void_p,C.POINTER(self.FORMATETC)))
        return fn(data,C.byref(fmt))==0

    def _files(self,data):
        C=self.C;fmt=self.FORMATETC(15,None,1,-1,1);medium=self.STGMEDIUM()
        fn=self._method(data,3,C.WINFUNCTYPE(C.c_long,C.c_void_p,C.POINTER(self.FORMATETC),C.POINTER(self.STGMEDIUM)))
        if fn(data,C.byref(fmt),C.byref(medium))!=0: raise ValueError('拖拽内容不是本地文件。')
        try:
            count=self.shell.DragQueryFileW(medium.handle,0xFFFFFFFF,None,0);result=[]
            for i in range(count):
                length=self.shell.DragQueryFileW(medium.handle,i,None,0);buffer=C.create_unicode_buffer(length+1)
                self.shell.DragQueryFileW(medium.handle,i,buffer,length+1);result.append(buffer.value)
            return result
        finally:self.ole.ReleaseStgMedium(C.byref(medium))

    def dispose(self):
        if self.registered:self.ole.RevokeDragDrop(self.hwnd);self.registered=False
        if self.initialized:self.ole.OleUninitialize();self.initialized=False
