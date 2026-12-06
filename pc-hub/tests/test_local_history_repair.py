import json,os,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.storage import Storage
from adapters.local_history import synchronize,readonly,safe_rollout

def test_codex_actual_events_and_paths(tmp_path):
    home=tmp_path/'profile';sessions=home/'.codex'/'sessions'/'2026'/'01'/'01';sessions.mkdir(parents=True);path=sessions/'rollout.jsonl'
    events=[{'type':'response_item','timestamp':'2026-01-01T00:00:00Z','payload':{'type':'message','role':'user','content':[{'type':'input_text','text':'fixture question'}]}},{'type':'event_msg','payload':{'type':'user_message','message':'fixture question'}},{'type':'event_msg','payload':{'type':'agent_message','message':'fixture answer'}},{'type':'event_msg','payload':{'type':'token_count'}},{'type':'response_item','payload':{'type':'message','role':'assistant','content':[{'type':'output_text','text':'fixture reply'}]}}]
    path.write_text('\n'.join(map(json.dumps,events))+'\n',encoding='utf-8');db=sqlite3.connect(home/'.codex'/'state_5.sqlite');db.execute('create table threads(id,title,cwd,rollout_path)');alternate=str(path).replace('\\','/')
    if os.name=='nt':alternate='\\\\?\\'+alternate.replace('/','\\');alternate=alternate[:4]+alternate[4].swapcase()+alternate[5:]
    db.execute('insert into threads values(?,?,?,?)',('fixture','Example','sample',alternate));db.commit();db.close();store=Storage(tmp_path/'hub.db')
    result=synchronize(store,home,tmp_path/'app');assert result['codex']['messages_added']==3 and result['codex']['categories']['duplicate']==1 and result['codex']['categories']['non_message']==1
    row=store.sessions()[0];assert len(store.messages(row['id']))==3 and store.messages(row['id'])[0]['timestamp'].startswith('2026-01-01')
    assert synchronize(store,home,tmp_path/'app')['codex']['messages_added']==0

def test_snapshot_reads_wal_without_changing_source(tmp_path):
    source=tmp_path/'source.db';writer=sqlite3.connect(source);writer.execute('pragma journal_mode=wal');writer.execute('pragma wal_autocheckpoint=0');writer.execute('create table sample (value text)');writer.execute('insert into sample values (?)',('fixture',));writer.commit()
    names=[source,Path(str(source)+'-wal'),Path(str(source)+'-shm')];before={str(p):p.read_bytes() for p in names if p.exists()}
    with readonly(source) as reader:assert reader.execute('select count(*) from sample').fetchone()[0]==1
    assert {str(p):p.read_bytes() for p in names if p.exists()}==before;writer.close()

def test_safe_path_rejects_escape(tmp_path):
    base=tmp_path/'sessions';base.mkdir();outside=tmp_path/'outside.jsonl';outside.write_text('',encoding='utf-8')
    import pytest
    with pytest.raises(ValueError):safe_rollout(str(outside),base)
