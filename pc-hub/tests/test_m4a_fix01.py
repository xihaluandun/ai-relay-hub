import sys,time,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_m1 import setup

def test_slow_history_returns_without_blocking(setup,monkeypatch):
    import main
    c,_,_,_=setup;gate=threading.Event();started=threading.Event()
    def slow(store,**kwargs):started.set();gate.wait(3);return {}
    monkeypatch.setattr(main,'synchronize',slow)
    try:
        assert c.post('/api/admin/local-history',json={'enabled':True}).status_code==200
        before=time.monotonic();r=c.post('/api/admin/sync-local-history');assert r.status_code==200 and time.monotonic()-before<1
        assert started.wait(2);assert c.get('/api/health').status_code==200 and c.get('/api/admin/tunnel').status_code==200
    finally:gate.set()

def test_existing_desktop_focus(monkeypatch):
    import desktop_app, builtins
    original_import=builtins.__import__
    def no_gui_import(name,*args,**kwargs):
        if name in ('webview','pystray'):raise AssertionError('existing instance must not import GUI')
        return original_import(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',no_gui_import)
    monkeypatch.setattr(desktop_app,'load',lambda:{})
    monkeypatch.setattr(desktop_app,'healthy',lambda p:True)
    monkeypatch.setattr(desktop_app,'focus_existing',lambda:True)
    assert desktop_app.main()==0
