import asyncio, copy, io, sys, types
from pathlib import Path
import pytest, yaml
from fastapi.testclient import TestClient
from test_m1 import setup, paired
from core.config import PRESETS, normalize_apps, view as settings_view, update as settings_update
from core.platform_loader import load_windows
from core.auth import Auth
from core.files import Files
import main

class FakeBackend:
    def __init__(self,config):
        self.config=config;self.control=types.SimpleNamespace(config=config,status='可用');self.listener=types.SimpleNamespace(whitelist=[x['label'] for x in config.get('applications',[])],status='未启用');self.started=0;self.stopped=0
    def read_window(self):
        if not self.config.get('enabled'):return []
        return [{'source_app':x['label'],'session_id':'desktop-1-2','title':x['label']+' 窗口'} for x in self.config.get('applications',[]) if x['process_name'].casefold()=='workbuddy.exe']
    def scan_running_apps(self):return [{'label':'WorkBuddy','process_name':'WorkBuddy.exe'}]
    def validate_capabilities(self,config): pass
    async def watch_notifications(self, callback):
        self.started+=1;self.listener.status='模拟监听中'
        try: await asyncio.Event().wait()
        finally:self.stopped+=1
    def send_reply(self,*args): return True,'DISPATCHED'

def payload(settings):return {k:v for k,v in settings.items() if k!='desktop_presets'}

def test_legacy_settings_auto_complete_and_preserve(tmp_path,monkeypatch):
    config_path=tmp_path/'config.yaml';config_path.write_text('port: 8765\ncustom_feature: keep\ndesktop_adapters:\n  applications: [WorkBuddy, CustomApp]\n  paste_delay_ms: 720\n',encoding='utf-8')
    monkeypatch.setattr(main,'settings_path',config_path);monkeypatch.setattr(main,'storage_path',tmp_path/'data'/'relay_hub.db');monkeypatch.setattr(main,'config',{'port':8765});monkeypatch.setattr(main,'auth',Auth(tmp_path));monkeypatch.setattr(main,'files',Files(tmp_path,{}));monkeypatch.setattr(main,'advertise',lambda c:None)
    with TestClient(main.app,client=('127.0.0.1',12)) as c:
        result=c.get('/api/admin/settings');assert result.status_code==200
        data=result.json();assert data['desktop_apps'][0]=={'label':'WorkBuddy','process_name':'WorkBuddy.exe'}
        assert data['desktop_apps'][1]['process_name']=='CustomApp.exe' and data['desktop_enabled'] is False
        saved=yaml.safe_load(config_path.read_text(encoding='utf-8'));assert saved['custom_feature']=='keep' and saved['desktop_adapters']['paste_delay_ms']==720
        value=payload(data);value['max_upload_mb']=20;assert c.post('/api/admin/settings',json=value).status_code==200
        assert yaml.safe_load(config_path.read_text(encoding='utf-8'))['custom_feature']=='keep'

def test_legacy_file_without_desktop_block_is_upgraded(tmp_path,monkeypatch):
    config_path=tmp_path/'config.yaml';config_path.write_text('port: 8765\ncustom_feature: keep\n',encoding='utf-8')
    monkeypatch.setattr(main,'settings_path',config_path);monkeypatch.setattr(main,'storage_path',tmp_path/'data'/'relay_hub.db');monkeypatch.setattr(main,'config',{'port':8765});monkeypatch.setattr(main,'auth',Auth(tmp_path));monkeypatch.setattr(main,'files',Files(tmp_path,{}));monkeypatch.setattr(main,'advertise',lambda c:None)
    with TestClient(main.app,client=('127.0.0.1',12)) as c:
        settings=c.get('/api/admin/settings').json();saved=yaml.safe_load(config_path.read_text(encoding='utf-8'))
        assert saved['custom_feature']=='keep' and saved['desktop_adapters']['enabled'] is False
        assert settings['desktop_notifications_enabled'] is False and len(settings['desktop_presets'])>=4

def test_local_only_and_scan(setup,monkeypatch):
    c,_,_,_=setup;monkeypatch.setattr(main,'WINDOWS_AVAILABLE',True);monkeypatch.setattr(main,'load_windows',lambda conf:FakeBackend(conf))
    r=c.get('/api/admin/running-apps');assert r.status_code==200 and r.json()==[{'label':'WorkBuddy','process_name':'WorkBuddy.exe'}]
    remote=TestClient(main.app,client=('.'.join(['192','0','2','12']),14))
    assert remote.get('/api/admin/settings').status_code==403
    assert remote.post('/api/admin/settings',json={}).status_code==403
    assert remote.get('/api/admin/running-apps').status_code==403
    assert c.post('/api/admin/settings',json={},headers={'origin':'https://example.invalid'}).status_code==403

def test_admin_status_does_not_expose_page_titles(setup,monkeypatch):
    c,_,_,_=setup
    monkeypatch.setattr(main,'extension_sessions',{'gemini-tab-7':{'source_app':'gemini','title':'example-private-caption','socket':object()}})
    assert 'example-private-caption' not in c.get('/api/admin/state').text
    assert 'example-private-caption' not in c.get('/api/admin/sessions').text

def test_live_settings_updates_and_notification_lifecycle(setup,monkeypatch):
    c,_,file_service,_=setup;created=[]
    monkeypatch.setattr(main,'WINDOWS_AVAILABLE',True)
    def factory(conf):b=FakeBackend(conf);created.append(b);return b
    monkeypatch.setattr(main,'load_windows',factory);file_service.config=main.config
    data=payload(c.get('/api/admin/settings').json());data.update(desktop_enabled=True,desktop_allow_focus=True,desktop_notifications_enabled=True,ollama_enabled=False,max_upload_mb=20,desktop_apps=[{'label':'WorkBuddy','process_name':'WorkBuddy.exe'}])
    r=c.post('/api/admin/settings',json=data);assert r.status_code==200
    backend=created[-1];assert backend.config['enabled'] and backend.config['allow_window_focus'] and backend.listener.whitelist==['WorkBuddy']
    assert backend.started==1 and file_service.config['max_upload_mb']==20 and main.config['ollama_enabled'] is False
    assert any(x['source_app']=='WorkBuddy' for x in asyncio.run(main.sessions())) and not any(x['source_app']=='ollama' for x in asyncio.run(main.sessions()))
    with pytest.raises(OverflowError):file_service.upload(io.BytesIO(b'x'*(20*1024*1024+1)),'big.bin')
    data['desktop_apps']=[{'label':'Other','process_name':'Other.exe'}];assert c.post('/api/admin/settings',json=data).status_code==200
    assert backend.listener.whitelist==['Other'] and backend.stopped==1 and backend.started==2 and not any(x['source_app']=='WorkBuddy' for x in asyncio.run(main.sessions()))
    data['desktop_notifications_enabled']=False;data['desktop_enabled']=False;data['desktop_allow_focus']=False;data['ollama_enabled']=True
    assert c.post('/api/admin/settings',json=data).status_code==200
    assert backend.stopped==2 and main.desktop_backend is None and any(x['source_app']=='ollama' for x in asyncio.run(main.sessions()))

def test_notifications_can_run_when_desktop_focus_is_disabled(setup,monkeypatch):
    c,_,_,_=setup;created=[]
    monkeypatch.setattr(main,'WINDOWS_AVAILABLE',True)
    def factory(conf): b=FakeBackend(conf);created.append(b);return b
    monkeypatch.setattr(main,'load_windows',factory)
    data=payload(c.get('/api/admin/settings').json());data['desktop_notifications_enabled']=True;data['desktop_enabled']=False
    assert c.post('/api/admin/settings',json=data).status_code==200
    assert created[-1].started==1 and main.desktop_backend is created[-1] and created[-1].read_window()==[]
    data['desktop_notifications_enabled']=False
    assert c.post('/api/admin/settings',json=data).status_code==200 and created[-1].stopped==1

def test_invalid_and_failed_saves_rollback(setup,monkeypatch):
    c,_,_,_=setup;before=payload(c.get('/api/admin/settings').json());disk=main.settings_path.read_bytes()
    bad=copy.deepcopy(before);bad['desktop_apps']=[{'label':'Test','process_name':'../bad.exe'}]
    assert c.post('/api/admin/settings',json=bad).status_code==422
    assert main.settings_path.read_bytes()==disk and payload(c.get('/api/admin/settings').json())==before
    bad=copy.deepcopy(before);bad['desktop_enabled']='false'
    assert c.post('/api/admin/settings',json=bad).status_code==422
    monkeypatch.setattr(main,'atomic_save',lambda *a:(_ for _ in ()).throw(OSError('write failed')))
    new=copy.deepcopy(before);new['max_upload_mb']=100
    assert c.post('/api/admin/settings',json=new).status_code==500
    assert main.settings_path.read_bytes()==disk and payload(c.get('/api/admin/settings').json())==before

def test_existing_custom_upload_limit_is_preserved_until_changed():
    old={'max_upload_mb':35,'custom_feature':'keep'};values=payload(settings_view(old))
    values['ollama_enabled']=False
    updated=settings_update(old,values)
    assert updated['max_upload_mb']==35 and updated['custom_feature']=='keep'
    values['max_upload_mb']=36
    with pytest.raises(ValueError): settings_update(old,values)

def test_missing_desktop_components_reject_enable_without_saving(setup,monkeypatch):
    c,_,_,_=setup;monkeypatch.setattr(main,'WINDOWS_AVAILABLE',True)
    class MissingBackend(FakeBackend):
        def validate_capabilities(self,config): raise ImportError('missing optional component')
    monkeypatch.setattr(main,'load_windows',lambda conf:MissingBackend(conf))
    before=payload(c.get('/api/admin/settings').json());disk=main.settings_path.read_bytes()
    requested=copy.deepcopy(before);requested['desktop_enabled']=True
    result=c.post('/api/admin/settings',json=requested)
    assert result.status_code==503 and main.settings_path.read_bytes()==disk
    assert payload(c.get('/api/admin/settings').json())==before and main.desktop_backend is None

def test_ollama_switch_blocks_live_requests(setup,monkeypatch):
    c,auth,_,_=setup;token=paired(c,auth)
    current=payload(c.get('/api/admin/settings').json());current['ollama_enabled']=False
    assert c.post('/api/admin/settings',json=current).status_code==200
    def unexpected(*args): raise AssertionError('disabled adapter must not start')
    monkeypatch.setattr(main,'OllamaAdapter',unexpected)
    with c.websocket_connect('/ws?token='+token) as ws:
        ws.send_json({'type':'send_reply','source_app':'ollama','session_id':'default','text':'sample'})
        result=ws.receive_json();assert result['type']=='status_update' and result['status']=='error' and '已关闭' in result['summary']
def test_running_apps_are_deduplicated_filtered_and_never_read_captions(monkeypatch,capsys):
    backend=load_windows({'enabled':True,'applications':[{'label':'WorkBuddy','process_name':'WorkBuddy.exe'}]})
    names={1:'WorkBuddy.exe',2:'workbuddy.exe',3:'explorer.exe',4:'hidden.exe',5:'ExampleApp.exe',6:'TextInputHost.exe'}
    ps=types.ModuleType('psutil');ps.Process=lambda pid:types.SimpleNamespace(name=lambda:names[pid])
    gui=types.ModuleType('win32gui');gui.IsWindowVisible=lambda h:h!=4;gui.EnumWindows=lambda cb,param:[cb(h,param) for h in names]
    def forbidden(*args): raise AssertionError('caption access forbidden')
    gui.GetWindowText=forbidden;gui.GetWindowTextLength=forbidden
    proc=types.ModuleType('win32process');proc.GetWindowThreadProcessId=lambda h:(0,h)
    for name,module in [('psutil',ps),('win32gui',gui),('win32process',proc)]:monkeypatch.setitem(sys.modules,name,module)
    result=backend.scan_running_apps();assert result==[{'label':'ExampleApp','process_name':'ExampleApp.exe'},{'label':'WorkBuddy（国内版）','process_name':'WorkBuddy.exe'}]
    assert all(set(x)=={'label','process_name'} for x in result)
    windows=backend.read_window();assert len(windows)==2 and all(x['source_app']=='WorkBuddy' for x in windows)
    backend.config['applications']=[{'label':'Example','process_name':'ExampleApp.exe'}]
    windows=backend.read_window();assert len(windows)==1 and windows[0]['source_app']=='Example'
    assert capsys.readouterr().out==''

