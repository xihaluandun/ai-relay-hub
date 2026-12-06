from test_m1 import setup

def test_pair_code_expires_and_renews_after_use(setup,monkeypatch):
    c,auth,_,_=setup
    import core.auth as module
    values=iter([123456,654321]);monkeypatch.setattr(module.secrets,'randbelow',lambda n:next(values))
    auth.expiry=0;state=c.get('/api/admin/status').json();assert state['code']=='123456' and 0<state['pairing_expires_in']<=300
    assert c.post('/api/auth/pair',json={'pairing_code':'123456','device_name':'fixture'}).status_code==200
    fresh=c.get('/api/admin/status').json();assert fresh['code']=='654321' and fresh['pairing_expires_in']>0

def test_extension_reload_rate_limit(setup,monkeypatch):
    import main
    c,_,_,_=setup;monkeypatch.setattr(main,'last_extension_reload',-1000)
    with c.websocket_connect('/api/extension/ws?token='+main.secrets_store.values['extension']) as ext:
        ext.send_json({'type':'hello','extension_version':'0.0.1'});assert ext.receive_json()['type']=='reload_extension'
        ext.send_json({'type':'hello','extension_version':'0.0.1'});ext.send_json({'type':'ping'});assert ext.receive_json()['type']=='pong'
import yaml
from pathlib import Path

def test_workflow_yaml_structure():
    root=Path(__file__).resolve().parents[2]
    for file in ('ci.yml','release.yml'):
        data=yaml.load((root/'.github'/'workflows'/file).read_text(encoding='utf-8-sig'),Loader=yaml.BaseLoader)
        assert data['name'] and data['on'] is not None and data['jobs']
    release=yaml.load((root/'.github'/'workflows'/'release.yml').read_text(encoding='utf-8-sig'),Loader=yaml.BaseLoader)
    assert {'windows','android','publish'}<=set(release['jobs'])
    publish=release['jobs']['publish']['steps'][-1]['run']
    assert 'gh release view' in publish and 'gh release upload' in publish and '--clobber' in publish


def test_android_launch_background_uses_drawable_resources():
    import xml.etree.ElementTree as ET
    root=Path(__file__).resolve().parents[2]/'android-app/android/app/src/main/res'
    drawable='{http://schemas.android.com/apk/res/android}drawable'
    for directory in ('drawable','drawable-v21'):
        tree=ET.parse(root/directory/'launch_background.xml')
        assert all(not item.get(drawable,'').startswith('#') for item in tree.getroot().iter())


def test_extension_mirror_uses_latest_files(tmp_path):
    from core.extension_sync import sync_extension
    source=tmp_path/'browser-extension';source.mkdir();(source/'manifest.json').write_text('{"version":"0.5.0"}',encoding='utf-8');(source/'background.js').write_text('new',encoding='utf-8')
    target=sync_extension(tmp_path);assert (target/'background.js').read_text(encoding='utf-8')=='new'
    (source/'background.js').write_text('updated',encoding='utf-8');sync_extension(tmp_path);assert (target/'background.js').read_text(encoding='utf-8')=='updated'
