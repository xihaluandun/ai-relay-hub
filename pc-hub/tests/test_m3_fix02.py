import asyncio, ctypes, json, struct, sys, types
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.storage import Storage, project_leaf, session_key
from core.platform_loader import load_windows
from test_m1 import setup, paired
import main

def test_sqlite_persistence_groups_usage_and_checkins(tmp_path):
    path=tmp_path/'data'/'relay_hub.db';store=Storage(path)
    source='mock';session='test';sid=store.ensure_session(source,session,'Session')
    message={'type':'message_received','event_id':'event-one','source_app':source,'session_id':session,'markdown_text':'**hello**','media':[{'type':'image','url':'https://example.invalid/image.png'}],'attachments':[{'name':'sample.txt'}]}
    assert store.record(message,fingerprint='fingerprint-one') and not store.record(message,fingerprint='fingerprint-one')
    group=store.create_group('Project');store.assign(sid,group['id'])
    item=store.create_checkin('Service','https://example.invalid/checkin','09:00');assert store.toggle_checkin(item['id'],'2026-01-02')
    reopened=Storage(path);assert reopened.sessions()[0]['unread']==1 and reopened.sessions()[0]['group_id']==group['id']
    m=reopened.messages(sid)[0];assert m['markdown_text']=='**hello**' and m['media'][0]['type']=='image' and m['attachments'][0]['name']=='sample.txt'
    assert reopened.groups()[0]['name']=='Project'
    assert reopened.checkins('2026-01-02')[0]['checked'] is True and reopened.checkins('2026-01-03')[0]['checked'] is False
    assert reopened.mark_read(sid) and reopened.sessions()[0]['unread']==0

def test_group_crud_and_hook_project_name(setup):
    c,auth,_,_=setup;token=paired(c,auth);h={'Authorization':'Bearer '+token}
    assert c.get('/api/groups').status_code==401
    hook={'Authorization':'Bearer '+main.secrets_store.values['hook']}
    path='alpha'+chr(92)+'beta'+chr(92)+'project'
    r=c.post('/api/hooks/event',headers=hook,json={'event':'SessionStart','source_app':'codex','session_id':'one','cwd':path});assert r.status_code==200
    groups=c.get('/api/groups',headers=h).json();assert any(x['name']=='project' for x in groups) and 'alpha' not in json.dumps(groups)
    created=c.post('/api/groups',headers=h,json={'name':'Study'}).json();gid=created['id']
    assert c.patch('/api/groups/'+gid,headers=h,json={'name':'Renamed'}).status_code==200
    sid=session_key('codex','one');assert c.post('/api/sessions/'+sid+'/group',headers=h,json={'group_id':gid}).status_code==200
    assert c.get('/api/history/sessions',headers=h).json()[0]['group_id']==gid
    assert c.delete('/api/groups/'+gid,headers=h).status_code==200
    assert project_leaf(path)=='project'

def test_history_and_checkin_apis_require_auth(setup):
    c,auth,_,_=setup
    for url in ['/api/history/sessions','/api/history/messages?session_id=x','/api/checkins']:
        assert c.get(url).status_code==401
    token=paired(c,auth);h={'Authorization':'Bearer '+token}
    item=c.post('/api/checkins',headers=h,json={'name':'Example','url':'https://example.invalid/','reminder_time':'09:30'});assert item.status_code==200
    ident=item.json()['id'];assert c.post('/api/checkins/'+ident+'/toggle',headers=h).status_code==200 and c.get('/api/checkins',headers=h).json()[0]['checked']
    assert c.delete('/api/checkins/'+ident,headers=h).status_code==200

def test_native_clipboard_payload_retry_and_error(tmp_path):
    load_windows({});from hub_platform.windows.clipboard import put_files,ClipboardError
    buffer=ctypes.create_string_buffer(2048);seen={'opens':0,'set':None,'freed':[],'sleeps':[]}
    class Kernel:
        def GlobalAlloc(self,flags,size): seen['flags']=flags;return 0x100000123
        def GlobalLock(self,h): return ctypes.addressof(buffer)
        def GlobalUnlock(self,h): return 1
        def GlobalFree(self,h):seen['freed'].append(h);return 0
    class User:
        def OpenClipboard(self,owner):seen['opens']+=1;return seen['opens']>=3
        def EmptyClipboard(self):return 1
        def SetClipboardData(self,fmt,h):seen['set']=(fmt,h);return h
        def CloseClipboard(self):return 1
    path=tmp_path/'sample.pdf';put_files([path],123,api=(User(),Kernel()),sleep=lambda n:seen['sleeps'].append(n),get_error=lambda:5)
    payload=buffer.raw;assert struct.unpack('<IiiII',payload[:20])==(20,0,0,0,1)
    expected=(str(path)+'\0\0').encode('utf-16le');assert payload[20:20+len(expected)]==expected
    assert seen['flags']==0x42 and seen['set']==(15,0x100000123) and seen['sleeps']==[.05,.05] and seen['freed']==[]
    class Busy(User):
        def OpenClipboard(self,owner):return 0
    with pytest.raises(ClipboardError) as exc:put_files([path],123,api=(Busy(),Kernel()),sleep=lambda n:None,get_error=lambda:5)
    assert exc.value.error_code=='CLIPBOARD_OPEN_5' and seen['freed'][-1]==0x100000123
