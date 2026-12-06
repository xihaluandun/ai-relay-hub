import hashlib,io,json,sys,threading,time,os,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_m1 import setup
from core.tunnel import Tunnel
from core.storage import Storage
from adapters.local_history import synchronize

def test_official_download_verified_and_started(tmp_path,monkeypatch):
    import core.tunnel as mod
    monkeypatch.setattr(mod,'os',types.SimpleNamespace(name='nt',environ=os.environ,replace=os.replace))
    payload=b'MZ'+b'fixture-executable';checksum=hashlib.sha256(payload).hexdigest();started=threading.Event();release=threading.Event()
    class Resp(io.BytesIO):
        def __init__(self,data,url):super().__init__(data);self.url=url
        def geturl(self):return self.url
        def read(self,*args):
            if self.url.endswith('fixture.exe'):started.set();release.wait(3)
            return super().read(*args)
    metadata={'assets':[{'name':'cloudflared-windows-amd64.exe','size':len(payload),'digest':'sha256:'+checksum,'browser_download_url':'https://github.com/cloudflare/cloudflared/releases/download/v1/fixture.exe'}]}
    def open_mock(req,timeout):
        url=req.full_url
        return Resp(json.dumps(metadata).encode(),url) if 'api.github.com' in url else Resp(payload,'https://release-assets.githubusercontent.com/fixture.exe')
    class Proc:
        stdout=io.StringIO('https://sample.trycloudflare.com\n')
        def poll(self):return None
        def terminate(self):pass
        def wait(self,timeout):pass
    monkeypatch.setattr(mod.urllib.request,'urlopen',open_mock);monkeypatch.setattr(mod.shutil,'which',lambda _:None);monkeypatch.setattr(mod.platform,'machine',lambda:'AMD64');monkeypatch.setattr(mod.subprocess,'Popen',lambda *a,**kw:Proc())
    t=Tunnel(tmp_path,8765);state=t.start();assert state['phase']=='downloading';assert started.wait(2);assert t.state()['download_percent']==0
    worker=t._worker;release.set();worker.join(timeout=4);assert not worker.is_alive()
    assert (tmp_path/'data'/'bin'/'cloudflared.exe').read_bytes()==payload
    for _ in range(100):
        if t.state()['url']:break
        time.sleep(.01)
    assert t.state()['url']=='https://sample.trycloudflare.com' and t.state()['download_percent']==100

def test_download_rejects_checksum_and_offers_link(tmp_path,monkeypatch):
    import core.tunnel as mod
    monkeypatch.setattr(mod,'os',types.SimpleNamespace(name='nt',environ=os.environ,replace=os.replace))
    class Resp(io.BytesIO):
        def __init__(self,data,url):super().__init__(data);self.url=url
        def geturl(self):return self.url
    payload=b'MZfixture';metadata={'assets':[{'name':'cloudflared-windows-amd64.exe','size':len(payload),'digest':'sha256:'+'0'*64,'browser_download_url':'https://github.com/cloudflare/cloudflared/releases/download/v1/fixture.exe'}]}
    def open_mock(req,timeout):return Resp(json.dumps(metadata).encode(),req.full_url) if 'api.github.com' in req.full_url else Resp(payload,'https://release-assets.githubusercontent.com/file')
    monkeypatch.setattr(mod.urllib.request,'urlopen',open_mock);monkeypatch.setattr(mod.shutil,'which',lambda _:None);monkeypatch.setattr(mod.platform,'machine',lambda:'AMD64')
    t=Tunnel(tmp_path,8765);t.start();worker=t._worker
    if worker:worker.join(timeout=4)
    state=t.state();assert state['phase']=='error' and '官方下载' in state['error'] and state['download_url'].startswith('https://github.com/cloudflare/')
    assert not (tmp_path/'data'/'bin'/'cloudflared.exe').exists()

def test_source_results_and_missing_files(tmp_path):
    import sqlite3
    home=tmp_path/'home';codex=home/'.codex';codex.mkdir(parents=True);db=sqlite3.connect(codex/'state_5.sqlite');db.execute('create table threads(id,title,cwd,rollout_path)');db.execute('insert into threads values(?,?,?,?)',('id','fixture','project',None));db.commit();db.close()
    store=Storage(tmp_path/'db');updates=[];result=synchronize(store,home,tmp_path/'app',progress=lambda current,rows:updates.append((current,rows)))
    assert result['codex']['sessions_added']==1 and result['codex']['messages_added']==0
    assert result['antigravity']['status']=='missing' and result['cherry']['status']=='missing'
    assert updates[0][0]=='codex' and updates[-1][0] is None
    assert synchronize(store,home,tmp_path/'app')['codex']['sessions_added']==0

def test_release_page_fallback_when_api_denied(monkeypatch):
    import core.tunnel as mod,urllib.error
    class Resp(io.BytesIO):
        def __init__(self,data,url):super().__init__(data);self.url=url
        def geturl(self):return self.url
    def fake(req,timeout):
        if 'api.github.com' in req.full_url:raise urllib.error.HTTPError(req.full_url,403,'restricted',None,None)
        if req.full_url.endswith('/latest'):return Resp(b'','https://github.com/cloudflare/cloudflared/releases/tag/v1')
        html='<li><a href="/cloudflare/cloudflared/releases/download/v1/cloudflared-windows-amd64.exe">file</a><span>sha256:'+'a'*64+'</span></li>'
        return Resp(html.encode(),req.full_url)
    monkeypatch.setattr(mod.urllib.request,'urlopen',fake)
    link,digest,size=mod.release_asset('cloudflared-windows-amd64.exe');assert link.endswith('/v1/cloudflared-windows-amd64.exe') and digest=='sha256:'+'a'*64 and size==0

def test_history_progress_endpoint(setup,monkeypatch):
    import main
    c,_,_,_=setup;gate=threading.Event();started=threading.Event()
    def fake(store,progress=None):
        progress('codex',{});started.set();gate.wait(3)
        return {'codex':{'ok':True,'status':'done','sessions_added':2,'messages_added':3,'skipped':1}}
    monkeypatch.setattr(main,'synchronize',fake)
    try:
        assert c.post('/api/admin/local-history',json={'enabled':True}).status_code==200
        assert c.post('/api/admin/sync-local-history').json()['ok'];assert started.wait(2)
        state=c.get('/api/admin/sync-local-history').json();assert state['running'] and state['progress']['current']=='codex'
        gate.set()
        for _ in range(100):
            state=c.get('/api/admin/sync-local-history').json()
            if not state['running']:break
            time.sleep(.01)
        assert state['result']['codex']['sessions_added']==2 and state['result']['codex']['messages_added']==3 and state['completed_at']
    finally:gate.set()
