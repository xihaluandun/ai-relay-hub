import io, sys, copy
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketDenialResponse
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import main
from core.auth import Auth
from core.files import Files

@pytest.fixture
def setup(tmp_path, monkeypatch):
    auth=Auth(tmp_path); files=Files(tmp_path, {'allowed_roots':[str(tmp_path)]})
    monkeypatch.setattr(main,'settings_path',tmp_path/'config.yaml');monkeypatch.setattr(main,'storage_path',tmp_path/'data'/'relay_hub.db');monkeypatch.setattr(main,'config',{'port':8765,'mdns':False})
    monkeypatch.setattr(main,'auth',auth); monkeypatch.setattr(main,'files',files); monkeypatch.setattr(main,'advertise',lambda c:None);monkeypatch.setattr(main,'addresses',lambda:[]);monkeypatch.setattr(main,'sync_extension',lambda root:None)
    main.manager.connections.clear(); main.manager.approvals.clear()
    with TestClient(main.app, client=('127.0.0.1',1234)) as client: yield client, auth, files, tmp_path

def paired(client, auth):
    response=client.post('/api/auth/pair',json={'pairing_code':auth.code,'device_name':'test'})
    assert response.status_code==200
    return response.json()['token']

def test_pair_once_revoke(setup):
    c,a,_,_=setup; code=a.code
    assert c.post('/api/auth/pair',json={'pairing_code':'wrong'}).status_code==401
    token=paired(c,a)
    assert c.post('/api/auth/pair',json={'pairing_code':code}).status_code==401
    assert c.get('/api/files/roots',headers={'Authorization':'Bearer '+token}).status_code==200
    assert c.post('/api/admin/revoke').status_code==200
    assert c.get('/api/files/roots',headers={'Authorization':'Bearer '+token}).status_code==401

def test_auth_and_admin(setup):
    c,a,_,_=setup
    for url in ['/api/files/roots','/api/files/list?path=x','/api/files/thumbnail?path=x']:
        assert c.get(url).status_code==401
    assert c.post('/api/files/upload',files={'file':('a',b'a')}).status_code==401
    with pytest.raises(WebSocketDenialResponse) as exc:
        with c.websocket_connect('/ws'): pass
    assert exc.value.status_code==401
    with TestClient(main.app,client=('.'.join(['192','0','2','10']),1234)) as remote:
        assert remote.get('/admin').status_code==403
        assert remote.get('/api/admin/state').status_code==403
    assert c.get('/admin').status_code==200

def test_files(setup):
    c,a,f,root=setup; token=paired(c,a); h={'Authorization':'Bearer '+token}
    (root/'.ssh').mkdir(); (root/'.ssh'/'id_rsa').write_text('private'); (root/'.env').write_text('private')
    image=root/'photo.png'; Image.new('RGB',(600,400),'red').save(image)
    (root/'doc.txt').write_text('hello')
    r=c.get('/api/files/list',params={'path':str(root)},headers=h)
    assert r.status_code==200 and '.ssh' not in [x['name'] for x in r.json()] and '.env' not in [x['name'] for x in r.json()]
    assert c.get('/api/files/list',params={'path':str(root/'..')},headers=h).status_code==403
    assert c.get('/api/files/list',params={'path':str(root/'.ssh')},headers=h).status_code==403
    assert c.get('/api/files/thumbnail',params={'path':str(root/'.env')},headers=h).status_code==403
    r=c.get('/api/files/thumbnail',params={'path':str(image)},headers=h)
    assert r.status_code==200 and max(Image.open(io.BytesIO(r.content)).size)<=240
    assert c.get('/api/files/list',params={'path':str(root),'q':'photo'},headers=h).json()[0]['name']=='photo.png'
    up=c.post('/api/files/upload',files={'file':('test.txt',b'hello')},headers=h)
    assert up.status_code==200 and up.json()['size']==5 and f.uploaded(up.json()['file_id']).exists()

def test_websocket_flow(setup):
    c,a,_,root=setup; token=paired(c,a); p=root/'sample.txt'; p.write_text('x')
    with c.websocket_connect('/ws?token='+token) as ws:
        assert c.post('/api/admin/mock/message').status_code==200
        assert ws.receive_json()['type']=='message_received'
        c.post('/api/admin/mock/approval'); approval=ws.receive_json(); assert approval['type']=='approval_request'
        ws.send_json({'type':'approval_decision','event_id':approval['event_id'],'decision':'deny'})
        assert ws.receive_json()['decision']=='deny'
        ws.send_json({'type':'send_reply','source_app':'mock','session_id':'one','text':'hello','pc_file_paths':[str(p)],'uploaded_file_ids':[]})
        answer=ws.receive_json(); assert answer['type']=='message_received' and 'sample.txt' in answer['markdown_text']
