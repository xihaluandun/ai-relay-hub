import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketDenialResponse
from test_m1 import setup, paired
import main
from core.secrets_store import Secrets

@pytest.fixture
def env(setup, monkeypatch, tmp_path):
    client, auth, files, root = setup
    secrets=Secrets(root); monkeypatch.setattr(main,'secrets_store',secrets)
    main.pair_failures.clear(); main.extension_sessions.clear(); main.extension_connections.clear(); main.hook_waiters.clear()
    yield client,auth,files,root,secrets

@pytest.mark.parametrize('suffix',['pdf','txt','zip'])
def test_upload_suffix_and_limit(env, suffix):
    c,a,f,root,s=env; token=paired(c,a); h={'Authorization':'Bearer '+token}
    r=c.post('/api/files/upload',headers=h,files={'file':('name.'+suffix,b'abc')})
    assert r.status_code==200 and r.json()['file_id'].endswith('.'+suffix)
    assert f.uploaded(r.json()['file_id']).read_bytes()==b'abc'
    f.config['max_upload_mb']=0.000001
    assert c.post('/api/files/upload',headers=h,files={'file':('large.zip',b'abc')}).status_code==413

def test_rate_limit(env):
    c,a,*_=env
    for _ in range(4): assert c.post('/api/auth/pair',json={'pairing_code':'bad'}).status_code==401
    assert c.post('/api/auth/pair',json={'pairing_code':'bad'}).status_code==429
    assert c.post('/api/auth/pair',json={'pairing_code':a.code}).status_code==429

def test_revoke_closes_ws(env):
    c,a,*_=env; token=paired(c,a)
    from starlette.websockets import WebSocketDisconnect
    with c.websocket_connect('/ws?token='+token) as ws:
        c.post('/api/admin/revoke')
        with pytest.raises(WebSocketDisconnect): ws.receive_json()

def test_symlink_security(env):
    c,a,f,root,s=env
    blocked=root/'.ssh';blocked.mkdir();(blocked/'secret').write_text('x')
    alias=root/'alias'
    try: alias.symlink_to(blocked,target_is_directory=True)
    except OSError:
        if os.name != 'nt': raise
        result=subprocess.run(['cmd','/c','mklink','/J',str(alias),str(blocked)],capture_output=True)
        assert result.returncode == 0, 'cannot create directory junction for safety test'
    with pytest.raises(ValueError): f.safe(alias/'secret')

def test_extension_bridge(env):
    c,a,f,root,s=env; token=paired(c,a); path=root/'test.txt';path.write_text('hello');eh={'Authorization':'Bearer '+s.values['extension']}
    assert c.get('/api/extension/file-blob',params={'path':str(path)}).status_code==401
    with pytest.raises(WebSocketDenialResponse) as denied:
        with c.websocket_connect('/api/extension/ws?token=invalid'): pass
    assert denied.value.status_code==401
    assert c.get('/api/extension/file-blob',params={'path':str(path)},headers=eh).text=='hello'
    upload=c.post('/api/files/upload',headers={'Authorization':'Bearer '+token},files={'file':('sample.pdf',b'upload')}).json()
    assert c.get('/api/extension/file-blob',params={'file_id':upload['file_id']},headers=eh).content==b'upload'
    hidden=root/'.ssh';hidden.mkdir();(hidden/'x').write_text('x')
    assert c.get('/api/extension/file-blob',params={'path':str(hidden/'x')},headers=eh).status_code==403
    with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as ext:
        ext.send_json({'type':'register','session_id':'gemini-tab-1','source_app':'gemini','title':'test'})
        with c.websocket_connect('/ws?token='+token) as mobile:
            ext.send_json({'type':'message_received','session_id':'gemini-tab-1','source_app':'gemini','markdown_text':'hello'})
            assert mobile.receive_json()['markdown_text']=='hello'
            mobile.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-1','text':'reply','pc_file_paths':[str(path)],'uploaded_file_ids':[upload['file_id']]})
            command=ext.receive_json();assert command['text']=='reply' and command['pc_file_paths']==[str(path)] and command['uploaded_file_ids']==[upload['file_id']]

def test_hook_auth_and_timeout(env,monkeypatch):
    c,a,f,root,s=env; h={'Authorization':'Bearer '+s.values['hook']}
    assert c.post('/api/hooks/event',json={}).status_code==401
    with TestClient(main.app,client=('.'.join(['192','0','2','4']),1234)) as remote:
        assert remote.post('/api/hooks/event',headers=h,json={}).status_code==403
        assert remote.post('/api/hooks/approval',headers=h,json={}).status_code==403
    assert c.post('/api/hooks/event',headers=h,json={'event':'Stop'}).status_code==200
    monkeypatch.setitem(main.config,'hook_approval_timeout_seconds',0.05)
    assert c.post('/api/hooks/approval',headers=h,json={}).json()['decision']=='deny'

@pytest.mark.parametrize('decision',['approve','deny'])
def test_hook_mobile_decision(env,decision):
    c,a,f,root,s=env; token=paired(c,a);h={'Authorization':'Bearer '+s.values['hook']}
    with c.websocket_connect('/ws?token='+token) as mobile:
        with ThreadPoolExecutor() as pool:
            pending=pool.submit(c.post,'/api/hooks/approval',headers=h,json={'tool_name':'test','command_preview':'check'})
            event=mobile.receive_json();assert event['type']=='approval_request'
            mobile.send_json({'type':'approval_decision','event_id':event['event_id'],'decision':decision})
            assert pending.result(timeout=5).json()['decision']==decision

def test_hook_offline_fallback():
    script=Path(__file__).resolve().parents[1]/'adapters'/'hooks'/'relay_hook.py'
    env=os.environ.copy();env['AI_RELAY_PORT']='1';env['AI_RELAY_HOOK_SECRET']='dummy'
    result=subprocess.run([sys.executable,str(script),'--agent','generic','--mode','approval'],input='{}',text=True,capture_output=True,env=env,timeout=20)
    assert json.loads(result.stdout)=={'decision':'ask'}

