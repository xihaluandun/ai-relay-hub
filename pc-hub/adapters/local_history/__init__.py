"""Opt-in, read-only imports; no source values are logged."""
import hashlib, json, os, sqlite3, shutil, tempfile, time, ntpath
from pathlib import Path
from contextlib import contextmanager
from core.storage import project_leaf, session_key

@contextmanager
def readonly(path):
    """Copy DB and its WAL to a private short-lived directory; never write to source."""
    source=Path(path)
    if source.stat().st_size>512*1024*1024:raise ValueError('source too large')
    suffixes=('', '-wal', '-shm')
    def signature():
        out=[]
        for suffix in suffixes:
            f=Path(str(source)+suffix)
            try:
                stat=f.stat();out.append((stat.st_size,stat.st_mtime_ns))
            except FileNotFoundError:out.append(None)
        return tuple(out)
    with tempfile.TemporaryDirectory(prefix='relay-snapshot-') as directory:
        snapshot=Path(directory)/'snapshot.sqlite'
        for attempt in range(3):
            before=signature()
            for suffix in suffixes:
                dst=Path(str(snapshot)+suffix);src=Path(str(source)+suffix)
                if before[suffixes.index(suffix)] is None:dst.unlink(missing_ok=True);continue
                if before[suffixes.index(suffix)][0]>512*1024*1024:raise ValueError('source too large')
                shutil.copyfile(src,dst)
            if before==signature():break
            if attempt==2:raise OSError('source changed during snapshot')
            time.sleep(.05)
        db=sqlite3.connect(snapshot.resolve().as_uri()+'?mode=ro',uri=True,timeout=5)
        try:yield db
        finally:db.close()

def safe_rollout(value,base):
    raw=str(value or '')
    if raw.startswith('\\\\?\\UNC\\'):raw='\\\\'+raw[8:]
    elif raw.startswith('\\\\?\\'):raw=raw[4:]
    path=Path(os.path.normpath(raw));candidate=path.resolve();root=Path(base).resolve()
    if os.name=='nt':
        if ntpath.commonpath([ntpath.normcase(str(root)),ntpath.normcase(str(candidate))])!=ntpath.normcase(str(root)):raise ValueError('outside root')
    else:candidate.relative_to(root)
    return candidate

def rows(db,table,columns):
    found={r[1] for r in db.execute('PRAGMA table_info("'+table+'")')}
    if not found:return []
    selected=[c for c in columns if c in found]
    if not selected:return []
    db.row_factory=sqlite3.Row
    return db.execute('SELECT '+','.join('"'+c+'"' for c in selected)+' FROM "'+table+'"').fetchall()

def emit(store,source,session,text,direction,identity,timestamp=None):
    if not isinstance(text,str) or not text.strip():return False
    digest=hashlib.sha256((source+'\0'+str(session)+'\0'+str(identity)).encode()).hexdigest()
    event={'type':'send_reply' if direction=='outgoing' else 'message_received','event_id':digest,'source_app':source,'session_id':str(session),'markdown_text':text}
    if isinstance(timestamp,str) and timestamp:event['timestamp']=timestamp
    return store.record(event,direction=direction,fingerprint=digest,count_usage=False,unread=False)

def codex(store,home):
    dbpath=home/'.codex'/'state_5.sqlite';base=(home/'.codex'/'sessions').resolve()
    if not dbpath.is_file():return 0
    count=0
    with readonly(dbpath) as db:
        for r in rows(db,'threads',['id','title','cwd','rollout_path']):
            d=dict(r);sid=str(d.get('id',''));path=d.get('rollout_path')
            if not sid:continue
            key=store.ensure_session('codex',sid,d.get('title'));store.set_native_group(key,d.get('cwd',''))
            if not path:
                if hasattr(store,'classify'):store.classify('empty_session')
                continue
            try:
                try:p=safe_rollout(path,base)
                except ValueError:p=safe_rollout(path,base.parent/'archived_sessions')
                if p.stat().st_size>512*1024*1024:
                    if hasattr(store,'classify'):store.classify('oversized')
                    continue
                previous=None;previous_type=None;found_message=False
                with p.open('r',encoding='utf-8') as stream:
                    for i,line in enumerate(stream):
                        try:
                            event=json.loads(line);payload=event.get('payload',{});role=payload.get('role');content=payload.get('content',[])
                            if event.get('type')=='event_msg' and payload.get('type') in ('user_message','agent_message'):
                                role='user' if payload.get('type')=='user_message' else 'assistant';content=payload.get('message','')
                        except (ValueError,AttributeError):
                            if hasattr(store,'classify'):store.classify('invalid_json')
                            continue
                        if role not in ('user','assistant'):
                            if hasattr(store,'classify'):store.classify('non_message')
                            continue
                        text='\n'.join(x.get('text','') for x in content if isinstance(x,dict) and isinstance(x.get('text'),str)) if isinstance(content,list) else content
                        marker=(role,text)
                        if marker==previous and event.get('type')!=previous_type and event.get('type') in ('event_msg','response_item') and previous_type in ('event_msg','response_item'):
                            if hasattr(store,'classify'):store.classify('duplicate')
                            continue
                        previous=marker;previous_type=event.get('type');found_message=found_message or bool(text)
                        added=emit(store,'codex',sid,text,'outgoing' if role=='user' else 'incoming',i,event.get('timestamp'));count+=added
                        if not text and hasattr(store,'classify'):store.classify('empty_message')
                if not found_message and hasattr(store,'classify'):store.classify('empty_session')
            except (OSError,ValueError,UnicodeError) as exc:
                if hasattr(store,'classify'):store.classify('outside_root' if isinstance(exc,ValueError) and not isinstance(exc,UnicodeError) else 'missing_or_unreadable')
                continue
    return count

def antigravity(store,home):
    path=home/'.gemini'/'antigravity'/'conversation_summaries.db'
    if not path.is_file():return 0
    count=0
    with readonly(path) as db:
        for r in rows(db,'conversation_summaries',['conversation_id','title','workspace_uris','project_id','group_id']):
            d=dict(r);sid=str(d.get('conversation_id',''))
            if not sid:continue
            key=store.ensure_session('antigravity',sid,d.get('title'));store.set_native_group(key,d.get('workspace_uris') or d.get('project_id') or d.get('group_id') or '')
        for r in rows(db,'conversations_fts',['conversation_id','chunk_index','user_body','agent_body']):
            d=dict(r);sid=str(d.get('conversation_id',''))
            if not sid:continue
            for name,direction in [('user_body','outgoing'),('agent_body','incoming')]:count+=emit(store,'antigravity',sid,d.get(name,''),direction,str(d.get('chunk_index',''))+name)
    return count

def cherry(store,appdata):
    path=appdata/'CherryStudio'/'Data'/'agents.db'
    if not path.is_file():return 0
    count=0
    with readonly(path) as db:
        sessions=rows(db,'sessions',['id','name','agent_id']);messages=rows(db,'session_messages',['id','session_id','role','content'])
        if not sessions and not messages:store.source_empty=True
        for r in sessions:
            d=dict(r);sid=str(d.get('id',''))
            if sid:store.set_native_group(store.ensure_session('cherry',sid,d.get('name')),d.get('agent_id') or '')
        for r in messages:
            d=dict(r);sid=str(d.get('session_id',''))
            if sid:count+=emit(store,'cherry',sid,d.get('content',''),'outgoing' if d.get('role')=='user' else 'incoming',d.get('id',''))
    return count

class CountingStore:
    def __init__(self,store,source):
        self.store=store;self.source=source;self.known={row['id'] for row in store.sessions()};self.sessions_added=0;self.skipped=0;self.categories={};self.source_empty=False
    def classify(self,name):
        self.categories[name]=self.categories.get(name,0)+1
        if name not in ('non_message','duplicate'):self.skipped+=1
    def __getattr__(self,name):return getattr(self.store,name)
    def record(self,data,**kwargs):
        source=str(data.get('source_app','mock'))[:100];session=str(data.get('session_id','default'))[:200];key=session_key(source,session)
        inserted=self.store.record(data,**kwargs)
        if not inserted:self.classify('duplicate')
        if inserted and source==self.source and key not in self.known:self.known.add(key);self.sessions_added+=1
        return inserted
    def ensure_session(self,source,session,title=None):
        key=session_key(str(source)[:100],str(session)[:200]);result=self.store.ensure_session(source,session,title)
        if source==self.source and key not in self.known:self.known.add(key);self.sessions_added+=1
        return result

def synchronize(store,home=None,appdata=None,progress=None):
    home=Path(home or Path.home());appdata=Path(appdata or os.environ.get('APPDATA',home));result={}
    sources=[('codex',codex,home,home/'.codex'/'state_5.sqlite'),('antigravity',antigravity,home,home/'.gemini'/'antigravity'/'conversation_summaries.db'),('cherry',cherry,appdata,appdata/'CherryStudio'/'Data'/'agents.db')]
    for name,fn,arg,path in sources:
        if progress:progress(name,dict(result))
        if not path.is_file():result[name]={'ok':True,'status':'missing','sessions_added':0,'messages_added':0,'skipped':0,'count':0};continue
        counter=CountingStore(store,name)
        try:
            count=fn(counter,arg);result[name]={'ok':True,'status':'empty' if counter.source_empty else 'done','sessions_added':counter.sessions_added,'messages_added':count,'skipped':counter.skipped,'categories':dict(counter.categories),'count':count}
        except Exception:result[name]={'ok':False,'status':'error','sessions_added':counter.sessions_added,'messages_added':0,'skipped':counter.skipped+1,'count':0}
    if progress:progress(None,dict(result))
    return result
