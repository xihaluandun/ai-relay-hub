import ctypes, struct, time, sys
from ctypes import wintypes

class ClipboardError(Exception):
    def __init__(self,stage,code):
        self.stage=stage;self.code=int(code or 0);super().__init__(stage)
    @property
    def error_code(self): return 'CLIPBOARD_'+self.stage+'_'+str(self.code)

def make_payload(paths):
    if not paths: raise ValueError('empty file list')
    encoded=('\0'.join(str(path) for path in paths)+'\0\0').encode('utf-16le')
    return struct.pack('<IiiII',20,0,0,0,1)+encoded

def libraries():
    user=ctypes.WinDLL('user32',use_last_error=True);kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    user.OpenClipboard.argtypes=[wintypes.HWND];user.OpenClipboard.restype=wintypes.BOOL
    user.EmptyClipboard.argtypes=[];user.EmptyClipboard.restype=wintypes.BOOL
    user.SetClipboardData.argtypes=[wintypes.UINT,ctypes.c_void_p];user.SetClipboardData.restype=ctypes.c_void_p
    user.CloseClipboard.argtypes=[];user.CloseClipboard.restype=wintypes.BOOL
    kernel.GlobalAlloc.argtypes=[wintypes.UINT,ctypes.c_size_t];kernel.GlobalAlloc.restype=ctypes.c_void_p
    kernel.GlobalLock.argtypes=[ctypes.c_void_p];kernel.GlobalLock.restype=ctypes.c_void_p
    kernel.GlobalUnlock.argtypes=[ctypes.c_void_p];kernel.GlobalUnlock.restype=wintypes.BOOL
    kernel.GlobalFree.argtypes=[ctypes.c_void_p];kernel.GlobalFree.restype=ctypes.c_void_p
    return user,kernel

def put_files(paths,owner,api=None,sleep=time.sleep,get_error=None):
    return put_payload(make_payload(paths),15,owner,api,sleep,get_error)

def put_text(text,owner,api=None,sleep=time.sleep,get_error=None):
    return put_payload((text+'\0').encode('utf-16le'),13,owner,api,sleep,get_error)

def put_payload(payload,fmt,owner,api=None,sleep=time.sleep,get_error=None):
    user,kernel=api or libraries();get_error=get_error or ctypes.get_last_error
    handle=kernel.GlobalAlloc(0x0002|0x0040,len(payload))
    if not handle: raise ClipboardError('ALLOC',get_error())
    transferred=False;opened=False
    try:
        pointer=kernel.GlobalLock(handle)
        if not pointer: raise ClipboardError('LOCK',get_error())
        try: ctypes.memmove(pointer,payload,len(payload))
        finally:
            if hasattr(ctypes,'set_last_error'): ctypes.set_last_error(0)
            unlocked=kernel.GlobalUnlock(handle)
            if not unlocked and get_error(): raise ClipboardError('UNLOCK',get_error())
        for attempt in range(5):
            if user.OpenClipboard(owner): opened=True;break
            if attempt<4: sleep(.05)
        if not opened: raise ClipboardError('OPEN',get_error())
        if not user.EmptyClipboard(): raise ClipboardError('EMPTY',get_error())
        if not user.SetClipboardData(fmt,handle): raise ClipboardError('SET',get_error())
        transferred=True
    finally:
        close_error=None
        if opened:
            closed=user.CloseClipboard()
            if not closed and sys.exc_info()[0] is None: close_error=ClipboardError('CLOSE',get_error())
        if not transferred: kernel.GlobalFree(handle)
        if close_error: raise close_error
