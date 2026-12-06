import ctypes,json,sqlite3,sys,types
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.storage import Storage
from adapters.local_history import synchronize
from core.platform_loader import load_windows

def test_local_importers_readonly_dedup_and_groups(tmp_path):
    home=tmp_path/'profile'; app=tmp_path/'app'; sessions=home/'.codex'/'sessions'/'2026'/'01'/'01';sessions.mkdir(parents=True)
    log=sessions/'fixture.jsonl';log.write_text(json.dumps({'payload':{'role':'user','content':[{'text':'sample question'}]}})+'\n',encoding='utf-8')
    db=sqlite3.connect(home/'.codex'/'state_5.sqlite');db.execute('create table threads(id,title,cwd,rollout_path)');db.execute('insert into threads values(?,?,?,?)',('s','Example','C:/private/Project',str(log)));db.commit();db.close()
    ag=home/'.gemini'/'antigravity';ag.mkdir(parents=True);db=sqlite3.connect(ag/'conversation_summaries.db');db.execute('create table conversation_summaries(conversation_id,title,workspace_uris)');db.execute('insert into conversation_summaries values(?,?,?)',('a','Example','C:/private/Research'));db.execute('create table conversations_fts(conversation_id,chunk_index,user_body,agent_body)');db.execute('insert into conversations_fts values(?,?,?,?)',('a',0,'question','answer'));db.commit();db.close()
    cherry=app/'CherryStudio'/'Data';cherry.mkdir(parents=True);db=sqlite3.connect(cherry/'agents.db');db.execute('create table sessions(id,name,agent_id)');db.execute('insert into sessions values(?,?,?)',('c','Example','agent'));db.execute('create table session_messages(id,session_id,role,content)');db.execute('insert into session_messages values(?,?,?,?)',('m','c','assistant','example answer'));db.commit();db.close()
    before={p:p.read_bytes() for p in [log,home/'.codex'/'state_5.sqlite',ag/'conversation_summaries.db',cherry/'agents.db']};store=Storage(tmp_path/'hub.db')
    result=synchronize(store,home,app);assert all(x['ok'] for x in result.values()) and sum(x['count'] for x in result.values())==4
    assert sum(x['count'] for x in synchronize(store,home,app).values())==0
    assert {p:p.read_bytes() for p in before}==before
    sessions=store.sessions();assert {x['native_group'] for x in sessions}=={'Project','Research','agent'}
    sid=next(x['id'] for x in sessions if x['source_app']=='codex');inner=store.create_internal_group('codex','Subgroup');store.assign_internal(sid,inner['id']);a=store.create_collection('Topic A');b=store.create_collection('Topic B');store.collection_assign(a['id'],sid);store.collection_assign(b['id'],sid)
    assert next(x for x in store.sessions() if x['id']==sid)['internal_group_id']==inner['id'] and all(sid in x['sessions'] for x in store.collections())
    store.collection_assign(a['id'],sid,False);assert next(x for x in store.sessions() if x['id']==sid)['internal_group_id']==inner['id']

def test_text_clipboard_native_retry():
    load_windows({});from hub_platform.windows.clipboard import put_text
    buffer=ctypes.create_string_buffer(256);calls=[]
    class Kernel:
        def GlobalAlloc(self,f,n):return 0x100000001
        def GlobalLock(self,h):return ctypes.addressof(buffer)
        def GlobalUnlock(self,h):return 1
        def GlobalFree(self,h):return 0
    class User:
        def OpenClipboard(self,h):calls.append('open');return len(calls)>1
        def EmptyClipboard(self):return 1
        def SetClipboardData(self,fmt,h):assert fmt==13;return h
        def CloseClipboard(self):return 1
    put_text('sample',1,api=(User(),Kernel()),sleep=lambda _:None,get_error=lambda:0)
    assert len(calls)==2 and buffer.raw.startswith('sample\0'.encode('utf-16le'))

from test_m2 import env
from test_m1 import paired, setup

def test_web_history_catalog_and_sync_receipt(env):
    c,auth,_,_,secrets=env;token=paired(c,auth);headers={'Authorization':'Bearer '+token}
    with c.websocket_connect('/api/extension/ws?token='+secrets.values['extension']) as ext:
        ext.send_json({'type':'register','source_app':'gemini','session_id':'gemini-tab-1','title':'Example'})
        with c.websocket_connect('/ws?token='+token) as phone:
            ext.send_json({'type':'history_catalog','source_app':'gemini','session_id':'gemini-tab-1','items':[{'title':'Example','url':'https://gemini.google.com/app/sample?ignored=1'},{'title':'Bad','url':'https://example.invalid/app/sample'}]})
            ext.send_json({'type':'history_batch','source_app':'gemini','session_id':'gemini-tab-1','messages':[{'direction':'outgoing','markdown_text':'question'},{'direction':'incoming','markdown_text':'answer'}]})
            message=phone.receive_json();assert message['type']=='history_synced' and message['count']==2
            rows=c.get('/api/history/sessions',headers=headers).json();catalog=[x for x in rows if '-web-' in x['session_id']];assert len(catalog)==1
            assert c.post('/api/history/open',headers=headers,json={'source_app':'gemini','session_id':catalog[0]['session_id']}).status_code==200
            command=ext.receive_json();assert command['type']=='open_history' and command['url']=='https://gemini.google.com/app/sample'
            ext.send_json({'type':'history_batch','source_app':'gemini','session_id':'gemini-tab-1','messages':[{'direction':'outgoing','markdown_text':'question'},{'direction':'incoming','markdown_text':'answer'}]})
            assert phone.receive_json()['count']==0

