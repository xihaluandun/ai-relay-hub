import asyncio, struct, subprocess, sys, types
from pathlib import Path
from core.platform_loader import load_windows
from adapters.desktop_ui import DesktopAdapter
from test_m1 import setup, paired
import main

class Manager:
    def __init__(self): self.events=[]
    async def broadcast(self,e): self.events.append(e)
class Backend:
    config={'applications':['WorkBuddy']}
    def __init__(self): self.calls=[]
    def read_window(self): return [{'source_app':'WorkBuddy','session_id':'desktop-11-22','title':'WorkBuddy 桌面窗口'}]
    def send_reply(self,session,text,paths): self.calls.append((session,text,paths));return True,'DISPATCHED'
class Socket:
    def __init__(self): self.messages=[]
    async def send_json(self,data): self.messages.append(data)

def test_notification_filter_and_forward():
    backend=Backend();manager=Manager();adapter=DesktopAdapter(backend,manager)
    asyncio.run(adapter.notification({'source_app':'Other','title':'test','text':'ignored'}))
    assert manager.events==[]
    asyncio.run(adapter.notification({'source_app':'WorkBuddy','title':'done','text':'hello'}))
    msg=manager.events[0];assert msg['source_app']=='WorkBuddy' and msg['session_id']=='desktop-11-22' and msg['type']=='message_received'
    backend.config={'applications':['WorkBuddy'],'notifications_enabled':False}
    asyncio.run(adapter.notification({'source_app':'WorkBuddy','title':'done','text':'suppressed'}))
    assert len(manager.events)==1
    win=load_windows({'applications':['WorkBuddy']})
    assert win.listener.match('WorkBuddy')=='WorkBuddy' and win.listener.match('Other') is None

def test_desktop_reply_paths_and_blacklist(setup,monkeypatch):
    client,auth,files,root=setup;backend=Backend();adapter=DesktopAdapter(backend,Manager());sock=Socket()
    monkeypatch.setattr(main,'desktop_backend',backend);monkeypatch.setattr(main,'desktop_adapter',adapter)
    path=root/'sample.txt';path.write_text('sample')
    asyncio.run(main.desktop_reply(sock,'WorkBuddy','desktop-11-22','hello',[str(path)],[],'r'))
    assert sock.messages[-1]['ok'] and backend.calls[-1][2]==[path.resolve()]
    blocked=root/'.ssh';blocked.mkdir();secret=blocked/'key';secret.write_text('x');before=len(backend.calls)
    asyncio.run(main.desktop_reply(sock,'WorkBuddy','desktop-11-22','hello',[str(secret)],[],'r2'))
    assert sock.messages[-1]['code']=='ATTACHMENT_INVALID' and len(backend.calls)==before

def test_desktop_windows_are_not_listed_as_browser_tabs(setup,monkeypatch):
    client,auth,_,_=setup;backend=Backend();monkeypatch.setattr(main,'desktop_backend',backend)
    token=paired(client,auth)
    all_sessions=client.get('/api/sessions',headers={'Authorization':'Bearer '+token}).json()
    assert any(s['session_id']=='desktop-11-22' for s in all_sessions)
    browser_sessions=client.get('/api/admin/sessions').json()['sessions']
    assert not any(s['session_id'].startswith('desktop-') for s in browser_sessions)

def test_clipboard_hdrop_and_window_sequence(monkeypatch,tmp_path):
    backend=load_windows({'enabled':True,'applications':['WorkBuddy'],'allow_window_focus':True,'paste_delay_ms':0})
    control=backend.control;path=tmp_path/'sample.pdf';path.write_bytes(b'x');captured=[];keys=[]
    cb=types.ModuleType('win32clipboard');cb.OpenClipboard=lambda owner:None;cb.CloseClipboard=lambda:None;cb.EmptyClipboard=lambda:None;cb.SetClipboardData=lambda fmt,data:captured.append((fmt,data))
    cons=types.ModuleType('win32con');cons.CF_HDROP=15;cons.CF_UNICODETEXT=13
    gui=types.ModuleType('win32gui');gui.IsWindow=lambda h:True;gui.GetForegroundWindow=lambda:11;gui.GetAncestor=lambda h,f:11;gui.CreateWindowEx=lambda *args:123;gui.DestroyWindow=lambda h:None
    proc=types.ModuleType('win32process');proc.GetWindowThreadProcessId=lambda h:(1,22)
    class Edit:
        def is_visible(self): return True
        def is_enabled(self): return True
        def window_text(self): return ''
        def set_focus(self): pass
    class Window:
        def set_focus(self): pass
        def descendants(self,control_type): return [Edit()]
    class Desktop:
        def __init__(self,backend): pass
        def window(self,handle): return Window()
    py=types.ModuleType('pywinauto');py.Desktop=Desktop;py.keyboard=types.SimpleNamespace(send_keys=keys.append)
    for name,module in [('win32clipboard',cb),('win32con',cons),('win32gui',gui),('win32process',proc),('pywinauto',py)]: monkeypatch.setitem(sys.modules,name,module)
    import hub_platform.windows.desktop_control as desktop_module
    from hub_platform.windows.clipboard import make_payload
    monkeypatch.setattr(desktop_module,'put_files',lambda paths,owner:captured.append((15,make_payload(paths))))
    monkeypatch.setattr(desktop_module,'put_text',lambda value,owner:captured.append((13,value)))
    def discover(): control.windows={'desktop-11-22':{'handle':11,'pid':22,'process_name':'WorkBuddy.exe'}};return []
    monkeypatch.setattr(control,'discover',discover)
    ok,code=control.send_reply('desktop-11-22','hello',[path]);assert ok and code=='DISPATCHED'
    fmt,payload=captured[0];assert fmt==15 and struct.unpack('<IiiII',payload[:20])==(20,0,0,0,1)
    assert payload[20:].decode('utf-16le')==str(path)+'\0\0'
    assert captured[1]==(13,'hello') and keys==['^v','^v','{ENTER}']
    keys.clear()
    def fail_text(value,owner): raise RuntimeError('clipboard busy')
    monkeypatch.setattr(desktop_module,'put_text',fail_text)
    assert control.send_reply('desktop-11-22','hello',[path])==(False,'TEXT_CLIPBOARD_FAILED_AFTER_ATTACH') and keys==['^v']
    keys.clear()
    def revoke_focus(_paths): control.config['allow_window_focus']=False
    monkeypatch.setattr(control,'attach_clipboard',revoke_focus)
    assert control.send_reply('desktop-11-22','hello',[path])==(False,'FOCUS_FAILED') and keys==[]
    control.config['allow_window_focus']=False;assert control.send_reply('desktop-11-22','hello',[path])==(False,'FOCUS_DISABLED')

def test_mobile_js_core():
    harness=Path(__file__).parent/'js'/'mobile_harness.cjs'
    result=subprocess.run(['node',str(harness)],capture_output=True,text=True,timeout=15)
    assert result.returncode==0,result.stderr

def test_fresh_process_imports_standard_platform():
    root=Path(__file__).resolve().parents[2]
    code="import sys;sys.path.insert(0,'pc-hub');import platform,main,uvicorn;assert callable(platform.system)"
    result=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True,timeout=30)
    assert result.returncode==0,result.stderr


def test_winrt_listener_polls_only_new_whitelisted_toasts(monkeypatch):
    backend=load_windows({'applications':['WorkBuddy']});listener=backend.listener;collected=[]
    safe=types.SimpleNamespace(id=1,app_info=types.SimpleNamespace(display_info=types.SimpleNamespace(display_name='WorkBuddy')),notification=types.SimpleNamespace(visual=types.SimpleNamespace(get_binding=lambda name:types.SimpleNamespace(get_text_elements=lambda:[types.SimpleNamespace(text='Done'),types.SimpleNamespace(text='Ready')]))))
    other=types.SimpleNamespace(id=2,app_info=types.SimpleNamespace(display_info=types.SimpleNamespace(display_name='Other')))
    class FakeListener:
        calls=0
        async def request_access_async(self): return 1
        def get_access_status(self): return 1
        async def get_notifications_async(self,kind):
            self.calls+=1;return [] if self.calls==1 else [safe,other]
    service=FakeListener()
    mgmt=types.ModuleType('winrt.windows.ui.notifications.management');mgmt.UserNotificationListener=types.SimpleNamespace(current=service);mgmt.UserNotificationListenerAccessStatus=types.SimpleNamespace(ALLOWED=1)
    notif=types.ModuleType('winrt.windows.ui.notifications');notif.NotificationKinds=types.SimpleNamespace(TOAST=1);notif.KnownNotificationBindings=types.SimpleNamespace(toast_generic='generic')
    winrt=types.ModuleType('winrt');windows=types.ModuleType('winrt.windows');ui=types.ModuleType('winrt.windows.ui');appmodel=types.ModuleType('winrt.windows.applicationmodel')
    winrt.windows=windows;windows.ui=ui;windows.applicationmodel=appmodel;ui.notifications=notif;notif.management=mgmt
    for name,module in [('winrt',winrt),('winrt.windows',windows),('winrt.windows.ui',ui),('winrt.windows.applicationmodel',appmodel)]:monkeypatch.setitem(sys.modules,name,module)
    monkeypatch.setitem(sys.modules,'winrt.windows.ui.notifications.management',mgmt);monkeypatch.setitem(sys.modules,'winrt.windows.ui.notifications',notif)
    waits=[0]
    async def tick(seconds):
        waits[0]+=1
        if waits[0]>=2: raise asyncio.CancelledError
    monkeypatch.setattr(asyncio,'sleep',tick)
    async def run():
        try: await listener.listen(lambda x: collect(x))
        except asyncio.CancelledError: pass
    async def collect(x): collected.append(x)
    asyncio.run(run())
    assert len(collected)==1 and collected[0]['source_app']=='WorkBuddy' and collected[0]['text']=='Ready'


def test_desktop_missing_dependency_degrades(monkeypatch):
    backend=load_windows({'enabled':True,'applications':['WorkBuddy']})
    monkeypatch.setitem(sys.modules,'win32gui',None)
    assert backend.read_window()==[] and '不可用' in backend.control.status
