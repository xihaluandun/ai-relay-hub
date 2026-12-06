import asyncio,io,json,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pytest
from test_m1 import setup,paired
from core.queue import SessionQueue
from core.tunnel import Tunnel
from core.desktop_helpers import check_update

@pytest.fixture
def anyio_backend():return "asyncio"

def test_remote_proxy_block(setup):
    c,_,_,_=setup
    for header in ({'CF-Connecting-IP':'redacted'},{'X-Forwarded-For':'redacted'}):
        for url in ['/admin','/admin/','/api/admin/settings','/api/admin/missing','/api/hooks/event','/api/hooks/missing']:
            assert c.get(url,headers=header).status_code==403
    assert c.get('/admin').status_code==200

def test_search_auth_and_dates(setup):
    c,a,_,_=setup;assert c.get('/api/history/search?q=needle').status_code==401
    import main
    main.storage.record({'type':'message_received','event_id':'srch1','source_app':'mock','session_id':'s','markdown_text':'demo needle','timestamp':'2026-01-02T10:00:00+00:00'})
    token=paired(c,a);headers={'Authorization':'Bearer '+token}
    assert len(c.get('/api/history/search?q=needle&start_date=2026-01-01&end_date=2026-01-03',headers=headers).json())==1
    assert c.get('/api/history/search?q=needle&start_date=2026-02-01',headers=headers).json()==[]

@pytest.mark.anyio
async def test_queue_order_cancel_and_resume():
    delivered=[];notices=[]
    async def dispatch(owner,data):delivered.append(data['request_id'])
    async def notify(owner,data):notices.append(data)
    q=SessionQueue(dispatch,notify);key=('mock','one');q.running.add(key)
    await q.enqueue(key,'owner',{'request_id':'a'});await q.enqueue(key,'owner',{'request_id':'b'});await q.enqueue(key,'owner',{'request_id':'c'})
    assert not delivered and notices[-1]['position']==3
    assert await q.cancel(key,'owner','b');await q.observe({'type':'status_update','source_app':'mock','session_id':'one','status':'idle'})
    await asyncio.gather(*list(q.tasks));assert delivered==['a','c']

def test_tunnel_parses_and_keeps_secret_in_ignored_file(tmp_path,monkeypatch):
    import core.tunnel as mod
    class Proc:
        stdout=io.StringIO('ready https://sample.trycloudflare.com\n')
        def poll(self):return None
        def terminate(self):pass
        def wait(self,timeout):pass
    seen={}
    def fake(args,**kwargs):seen['args']=args;seen['env']=kwargs['env'];return Proc()
    monkeypatch.setattr(mod.subprocess,'Popen',fake);t=Tunnel(tmp_path,8765);monkeypatch.setattr(t,'executable',lambda:'cloudflared');t.start();
    import time
    for _ in range(50):
        if t.url:break
        time.sleep(.01)
    assert t.url=='https://sample.trycloudflare.com' and 'dummy-fixture' not in json.dumps(t.state());t.stop()
    t.save_token('dummy-fixture');t.start('fixed');assert 'dummy-fixture' not in ' '.join(seen['args']) and seen['env']['TUNNEL_TOKEN']=='dummy-fixture'

def test_update_mock():
    class Response:
        def __enter__(self):return io.BytesIO(json.dumps({'tag_name':'v1','body':'fixture','html_url':'https://github.com/example/project/releases/tag/v1'}).encode())
        def __exit__(self,*args):pass
    assert check_update('example/project',opener=lambda *a,**k:Response())['version']=='v1'
    assert check_update('owner/ai-relay-hub')['ok'] is False

def test_browser_detection_mock(monkeypatch):
    import core.desktop_helpers as helpers
    monkeypatch.setattr(helpers.shutil,'which',lambda name: 'fixture' if name=='chrome.exe' else None)
    result=helpers.browsers();assert any(x['name']=='Chrome' and x['installed'] for x in result)

def test_remote_non_loopback_blocks_hook_and_admin():
    import main
    from fastapi.testclient import TestClient
    remote=TestClient(main.app,client=('external.example',123))
    for url in ['/admin','/api/admin/settings','/api/hooks/event']:
        assert remote.get(url).status_code==403

from test_m2 import env

def test_web_draft_conflict_replace(env):
    c,auth,_,_,secrets=env;token=paired(c,auth)
    with c.websocket_connect('/api/extension/ws?token='+secrets.values['extension']) as ext:
        ext.send_json({'type':'register','source_app':'gemini','session_id':'gemini-tab-2','title':'Fixture'})
        with c.websocket_connect('/ws?token='+token) as phone:
            phone.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-2','request_id':'one','text':'sample'})
            cmd=ext.receive_json();ext.send_json({'type':'reply_result','source_app':'gemini','session_id':'gemini-tab-2','request_id':cmd['request_id'],'ok':False,'code':'DRAFT_CONFLICT'})
            assert phone.receive_json()['code']=='DRAFT_CONFLICT'
            phone.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-2','request_id':'one','text':'sample','draft_policy':'replace'})
            cmd=ext.receive_json();assert cmd['draft_policy']=='replace'
            ext.send_json({'type':'reply_result','source_app':'gemini','session_id':'gemini-tab-2','request_id':cmd['request_id'],'ok':True,'code':'OK'})
            message=phone.receive_json()
            if message['type']=='queue_update':message=phone.receive_json()
            assert message['type']=='reply_ack' and message['ok']

def test_desktop_host_tray_lifecycle(monkeypatch):
    import desktop_app
    calls=[]
    class Closing:
        def __iadd__(self,fn):self.handler=fn;return self
    class Window:
        def __init__(self):self.events=types.SimpleNamespace(closing=Closing())
        def hide(self):calls.append('hide')
        def show(self):calls.append('show')
        def restore(self):pass
        def destroy(self):calls.append('destroy')
    window=Window()
    class Menu:
        def __init__(self,*args):pass
    class MenuItem:
        def __init__(self,*args,**kwargs):pass
    class Icon:
        def __init__(self,*args,**kwargs):pass
        def run(self):pass
        def stop(self):pass
    webview=types.SimpleNamespace(create_window=lambda *a,**k:window,start=lambda:window.events.closing.handler(),windows=[window])
    monkeypatch.setitem(sys.modules,'webview',webview);monkeypatch.setitem(sys.modules,'pystray',types.SimpleNamespace(Icon=Icon,Menu=Menu,MenuItem=MenuItem))
    class Server:
        def __init__(self,*args):self.started=False;self.should_exit=False
        def run(self):self.started=True
    monkeypatch.setattr(desktop_app.uvicorn,'Server',Server);monkeypatch.setattr(desktop_app,'load',lambda:{});monkeypatch.setattr(desktop_app,'healthy',lambda _:False);monkeypatch.setattr(desktop_app,'port_busy',lambda _:False)
    assert desktop_app.main()==0 and calls==['hide']
