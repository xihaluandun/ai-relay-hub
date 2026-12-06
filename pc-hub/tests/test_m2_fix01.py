import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from starlette.websockets import WebSocketDisconnect
from test_m1 import paired, setup
from test_m2 import env
import main

def test_explicit_failure_no_extension(env):
    c,a,_,_,_=env; token=paired(c,a)
    with c.websocket_connect('/ws?token='+token) as phone:
        phone.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-3','request_id':'client-one','text':'test'})
        result=phone.receive_json()
        assert result['type']=='reply_ack' and not result['ok'] and result['code']=='EXTENSION_OFFLINE' and result['request_id']=='client-one'

def test_reply_ack_and_unbound(env, capsys):
    c,a,_,root,s=env;token=paired(c,a);path=root/'demo.txt';path.write_text('example')
    with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as ext:
        ext.send_json({'type':'register','source_app':'grok','session_id':'grok-tab-9','title':'sample'})
        with c.websocket_connect('/ws?token='+token) as phone:
            phone.send_json({'type':'send_reply','source_app':'grok','session_id':'grok-tab-8','request_id':'a'})
            assert phone.receive_json()['code']=='SESSION_UNBOUND'
            phone.send_json({'type':'send_reply','source_app':'grok','session_id':'grok-tab-9','request_id':'b','text':'hello','pc_file_paths':[str(path)]})
            command=ext.receive_json(); assert command['type']=='send_reply' and command['pc_file_paths']==[str(path)]
            ext.send_json({'type':'reply_result','source_app':'grok','session_id':'grok-tab-9','request_id':command['request_id'],'ok':False,'code':'EDITOR_NOT_FOUND'})
            result=phone.receive_json();assert result['type']=='reply_ack' and result['request_id']=='b' and result['code']=='EDITOR_NOT_FOUND' and not result['ok']
            phone.send_json({'type':'send_reply','source_app':'grok','session_id':'grok-tab-9','request_id':'c','text':'hello'})
            command=ext.receive_json()
            ext.send_json({'type':'reply_result','source_app':'grok','session_id':'grok-tab-9','request_id':command['request_id'],'ok':True,'code':'OK'})
            result=phone.receive_json();assert result['ok'] and result['request_id']=='c'
            ext.send_json({'type':'status_update','source_app':'grok','session_id':'grok-tab-9','status':'idle'});assert phone.receive_json()['status']=='idle'
            phone.send_json({'type':'send_reply','source_app':'grok','session_id':'grok-tab-9','request_id':'d','text':'hello'})
            command=ext.receive_json()
            ext.send_json({'type':'reply_result','source_app':'grok','session_id':'grok-tab-9','request_id':command['request_id'],'ok':False,'code':'ATTACHMENT_DRAFT_PRESENT'})
            result=phone.receive_json();assert result['code']=='ATTACHMENT_DRAFT_PRESENT' and '未发送的附件' in result['summary']
    logs=capsys.readouterr().out
    assert 'hello' not in logs and str(path) not in logs and token not in logs

def test_disconnect_notifies_pending_reply(env):
    c,a,_,_,s=env;token=paired(c,a)
    with c.websocket_connect('/ws?token='+token) as phone:
        with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as ext:
            ext.send_json({'type':'register','source_app':'claude','session_id':'claude-tab-3','title':'test'})
            ext.send_json({'type':'message_received','source_app':'claude','session_id':'claude-tab-3','markdown_text':'ready'})
            phone.receive_json()
            phone.send_json({'type':'send_reply','source_app':'claude','session_id':'claude-tab-3','request_id':'x','text':'test'})
            assert ext.receive_json()['type']=='send_reply'
        ack=phone.receive_json();assert ack['code']=='EXTENSION_DISCONNECTED' and not ack['ok']

def test_reply_timeout_is_explicit(env,monkeypatch):
    c,a,_,_,s=env;token=paired(c,a);monkeypatch.setattr(main,'REPLY_TIMEOUT_SECONDS',0.05)
    with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as ext:
        ext.send_json({'type':'register','source_app':'gemini','session_id':'gemini-tab-4','title':'test'})
        with c.websocket_connect('/ws?token='+token) as phone:
            ext.send_json({'type':'message_received','source_app':'gemini','session_id':'gemini-tab-4','markdown_text':'ready'});phone.receive_json()
            phone.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-4','request_id':'timeout','text':'test'})
            assert ext.receive_json()['type']=='send_reply'
            ack=phone.receive_json();assert ack['code']=='EXTENSION_TIMEOUT' and not ack['ok']

def test_new_extension_replaces_old_and_reregisters(env):
    c,a,_,_,s=env;token=paired(c,a)
    with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as old:
        old.send_json({'type':'register','source_app':'gemini','session_id':'gemini-tab-3','title':'old'})
        with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as new:
            new.send_json({'type':'register','source_app':'gemini','session_id':'gemini-tab-3','title':'new'})
            with c.websocket_connect('/ws?token='+token) as phone:
                new.send_json({'type':'message_received','source_app':'gemini','session_id':'gemini-tab-3','markdown_text':'ready'})
                assert phone.receive_json()['type']=='message_received'
                phone.send_json({'type':'send_reply','source_app':'gemini','session_id':'gemini-tab-3','request_id':'new','text':'test'})
                msg=new.receive_json();assert msg['type']=='send_reply'
                new.send_json({'type':'reply_result','source_app':'gemini','session_id':'gemini-tab-3','request_id':msg['request_id'],'ok':False,'code':'SEND_DISABLED'})
                assert phone.receive_json()['code']=='SEND_DISABLED'

def test_admin_session_diagnostic(env):
    c,_,_,_,s=env
    with c.websocket_connect('/api/extension/ws?token='+s.values['extension']) as ext:
        ext.send_json({'type':'register','source_app':'claude','session_id':'claude-tab-7','title':'example'})
        with ThreadPoolExecutor() as pool:
            pending=pool.submit(c.post,'/api/admin/test-session',json={'source_app':'claude','session_id':'claude-tab-7','text':'check'})
            command=ext.receive_json()
            ext.send_json({'type':'reply_result','source_app':'claude','session_id':'claude-tab-7','request_id':command['request_id'],'ok':True,'code':'OK'})
            assert pending.result(timeout=5).json()['ok']

def test_browser_js_harness():
    harness=Path(__file__).parent/'js'/'bridge_harness.cjs'
    result=subprocess.run(['node',str(harness)],capture_output=True,text=True,timeout=15)
    assert result.returncode==0, result.stderr
