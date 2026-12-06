import hashlib, json, sqlite3, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

def now_iso(): return datetime.now(timezone.utc).isoformat()
def session_key(source,session): return hashlib.sha256((str(source)+'\0'+str(session)).encode('utf-8')).hexdigest()
def project_leaf(value):
    parts=str(value or '').replace('\\','/').rstrip('/').split('/')
    leaf=parts[-1].strip() if parts else ''
    return leaf[:120] if leaf not in ('.','..') and not any(ord(c)<32 for c in leaf) else ''
class Storage:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, source_app TEXT NOT NULL, session_id TEXT NOT NULL, title TEXT NOT NULL, updated_at TEXT NOT NULL, unread INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, session_key TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE, direction TEXT NOT NULL, kind TEXT NOT NULL, markdown TEXT NOT NULL, media_json TEXT NOT NULL, attachments_json TEXT NOT NULL, payload_json TEXT NOT NULL, timestamp TEXT NOT NULL, fingerprint TEXT, UNIQUE(session_key,fingerprint));
            CREATE TABLE IF NOT EXISTS groups (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS session_groups (session_key TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE, group_id TEXT NOT NULL REFERENCES groups(id) ON DELETE CASCADE);
            CREATE TABLE IF NOT EXISTS checkin_items (id TEXT PRIMARY KEY, name TEXT NOT NULL, url TEXT NOT NULL, reminder_time TEXT NOT NULL, checked_date TEXT);
            CREATE TABLE IF NOT EXISTS web_history (session_key TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE, url TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS global_collections (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS collection_sessions (collection_id TEXT NOT NULL REFERENCES global_collections(id) ON DELETE CASCADE, session_key TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE, PRIMARY KEY(collection_id,session_key));
            CREATE TABLE IF NOT EXISTS internal_groups (id TEXT PRIMARY KEY, source_app TEXT NOT NULL, name TEXT NOT NULL, UNIQUE(source_app,name));
            CREATE TABLE IF NOT EXISTS session_classification (session_key TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE, native_group TEXT, internal_group_id TEXT REFERENCES internal_groups(id) ON DELETE SET NULL);
            CREATE TABLE IF NOT EXISTS preferences (name TEXT PRIMARY KEY, value_json TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_messages_session_time ON messages(session_key,timestamp);
            """)
            # One-time migration preserves previously configured groups without changing their session membership.
            if not db.execute("SELECT 1 FROM preferences WHERE name='collections_migrated'").fetchone():
                db.execute('INSERT OR IGNORE INTO global_collections SELECT id,name,created_at FROM groups')
                db.execute('INSERT OR IGNORE INTO collection_sessions SELECT group_id,session_key FROM session_groups')
                db.execute("INSERT INTO preferences VALUES('collections_migrated','true')")
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON')
        try:
            yield db;db.commit()
        except Exception:
            db.rollback();raise
        finally: db.close()
    def ensure_session(self,source,session,title=None):
        source=str(source)[:100];session=str(session)[:200];sid=session_key(source,session);now=now_iso()
        with self.connect() as db:
            db.execute('INSERT INTO sessions(id,source_app,session_id,title,updated_at) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET title=CASE WHEN excluded.title<>excluded.session_id THEN excluded.title ELSE sessions.title END',(sid,source,session,str(title or session)[:200],now))
        return sid
    def record(self,data,direction='incoming',fingerprint=None,count_usage=True,unread=True):
        source=str(data.get('source_app','mock'))[:100];session=str(data.get('session_id','default'))[:200];sid=self.ensure_session(source,session,data.get('title'))
        timestamp=str(data.get('timestamp') or now_iso())[:80];eid=str(data.get('event_id') or uuid.uuid4().hex)[:200]
        kind=str(data.get('type','message_received'));markdown=str(data.get('markdown_text') or data.get('text') or data.get('command_preview') or data.get('summary') or '')[:200000]
        media=data.get('media') if isinstance(data.get('media'),list) else []
        attachments=data.get('attachments') if isinstance(data.get('attachments'),list) else []
        safe_payload={k:data[k] for k in ('type','event_id','source_app','session_id','title','markdown_text','command_preview','risk_level','actions','expires_in','can_reply','can_attach_file','timestamp','ok','summary','code','request_id') if k in data}
        safe_payload.update(type=kind,event_id=eid,source_app=source,session_id=session,timestamp=timestamp)
        with self.connect() as db:
            cursor=db.execute('INSERT OR IGNORE INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)',(eid,sid,direction,kind,markdown,json.dumps(media,ensure_ascii=False),json.dumps(attachments,ensure_ascii=False),json.dumps(safe_payload,ensure_ascii=False),timestamp,fingerprint))
            inserted=cursor.rowcount==1
            if inserted:
                db.execute('UPDATE sessions SET updated_at=?,unread=unread+? WHERE id=?',(timestamp,int(unread and direction=='incoming' and kind in ('message_received','approval_request')),sid))
        return inserted
    def sessions(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute('SELECT s.*,sg.group_id,sc.native_group,sc.internal_group_id FROM sessions s LEFT JOIN session_groups sg ON sg.session_key=s.id LEFT JOIN session_classification sc ON sc.session_key=s.id ORDER BY s.updated_at DESC')]
    def messages(self,sid):
        with self.connect() as db:
            rows=db.execute('SELECT * FROM messages WHERE session_key=? ORDER BY timestamp,rowid',(sid,)).fetchall()
            result=[]
            for row in rows:
                e=json.loads(row['payload_json']);e['direction']=row['direction'];e['markdown_text']=row['markdown'];e['media']=json.loads(row['media_json']);e['attachments']=json.loads(row['attachments_json']);e['fingerprint']=row['fingerprint'];result.append(e)
            return result
    def search_messages(self,q,start_date=None,end_date=None,sid=None):
        q=str(q).strip()
        if not q or len(q)>200:raise ValueError('关键词无效')
        for value in (start_date,end_date):
            if value:datetime.fromisoformat(value)
        sql="SELECT m.id,m.session_key,m.markdown,m.timestamp,s.source_app,s.session_id,s.title FROM messages m JOIN sessions s ON s.id=m.session_key WHERE instr(lower(m.markdown),lower(?))>0";args=[q]
        if start_date:sql+=' AND substr(m.timestamp,1,10)>=?';args.append(start_date[:10])
        if end_date:sql+=' AND substr(m.timestamp,1,10)<=?';args.append(end_date[:10])
        if sid:sql+=' AND m.session_key=?';args.append(sid)
        sql+=' ORDER BY m.timestamp DESC LIMIT 100'
        with self.connect() as db:
            result=[]
            for row in db.execute(sql,args):
                item=dict(row);text=item.pop('markdown');offset=text.lower().find(q.lower());item['snippet']=text[max(0,offset-70):offset+len(q)+70];result.append(item)
            return result
    def mark_read(self,sid):
        with self.connect() as db: return db.execute('UPDATE sessions SET unread=0 WHERE id=?',(sid,)).rowcount>0
    def groups(self):
        with self.connect() as db: return [dict(x) for x in db.execute('SELECT * FROM groups ORDER BY name COLLATE NOCASE')]
    def create_group(self,name):
        name=str(name).strip()
        if not name or len(name)>120: raise ValueError('分组名称无效')
        with self.connect() as db:
            gid=uuid.uuid4().hex;db.execute('INSERT INTO groups VALUES(?,?,?)',(gid,name,now_iso()))
        return {'id':gid,'name':name}
    def rename_group(self,gid,name):
        name=str(name).strip()
        if not name or len(name)>120: raise ValueError('分组名称无效')
        with self.connect() as db: return db.execute('UPDATE groups SET name=? WHERE id=?',(name,gid)).rowcount>0
    def delete_group(self,gid):
        with self.connect() as db: return db.execute('DELETE FROM groups WHERE id=?',(gid,)).rowcount>0
    def assign(self,sid,gid):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM sessions WHERE id=?',(sid,)).fetchone(): raise ValueError('会话不存在')
            if gid is None: db.execute('DELETE FROM session_groups WHERE session_key=?',(sid,));return
            if not db.execute('SELECT 1 FROM groups WHERE id=?',(gid,)).fetchone(): raise ValueError('分组不存在')
            db.execute('INSERT INTO session_groups VALUES(?,?) ON CONFLICT(session_key) DO UPDATE SET group_id=excluded.group_id',(sid,gid))
    def assign_project(self,source,session,value):
        leaf=project_leaf(value)
        if not leaf: return None
        sid=self.ensure_session(source,session)
        self.set_native_group(sid,leaf)
        with self.connect() as db:
            row=db.execute('SELECT id FROM groups WHERE name=?',(leaf,)).fetchone();gid=row['id'] if row else uuid.uuid4().hex
            if not row: db.execute('INSERT INTO groups VALUES(?,?,?)',(gid,leaf,now_iso()))
            db.execute('INSERT OR IGNORE INTO session_groups VALUES(?,?)',(sid,gid))
        return gid
    def add_web_history(self,source,session,title,url):
        sid=self.ensure_session(source,session,title)
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO web_history VALUES(?,?)',(sid,url))
    def web_history_url(self,source,session):
        with self.connect() as db:
            row=db.execute('SELECT url FROM web_history WHERE session_key=?',(session_key(source,session),)).fetchone()
            return row[0] if row else None
    def set_native_group(self,sid,value):
        leaf=project_leaf(value)
        with self.connect() as db: db.execute('INSERT INTO session_classification(session_key,native_group) VALUES(?,?) ON CONFLICT(session_key) DO UPDATE SET native_group=excluded.native_group',(sid,leaf))
    def collections(self):
        with self.connect() as db:
            return [{**dict(row),'sessions':[x[0] for x in db.execute('SELECT session_key FROM collection_sessions WHERE collection_id=?',(row['id'],))]} for row in db.execute('SELECT * FROM global_collections ORDER BY name').fetchall()]
    def create_collection(self,name):
        name=str(name).strip()
        if not name or len(name)>120: raise ValueError('名称无效')
        item={'id':uuid.uuid4().hex,'name':name,'created_at':now_iso()}
        with self.connect() as db: db.execute('INSERT INTO global_collections VALUES(:id,:name,:created_at)',item)
        return item
    def rename_collection(self,gid,name):
        name=str(name).strip()
        if not name or len(name)>120: raise ValueError('名称无效')
        with self.connect() as db:return db.execute('UPDATE global_collections SET name=? WHERE id=?',(name,gid)).rowcount>0
    def delete_collection(self,gid):
        with self.connect() as db:return db.execute('DELETE FROM global_collections WHERE id=?',(gid,)).rowcount>0
    def collection_assign(self,gid,sid,add=True):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM global_collections WHERE id=?',(gid,)).fetchone() or not db.execute('SELECT 1 FROM sessions WHERE id=?',(sid,)).fetchone(): raise ValueError('分组或会话不存在')
            if add:db.execute('INSERT OR IGNORE INTO collection_sessions VALUES(?,?)',(gid,sid))
            else:db.execute('DELETE FROM collection_sessions WHERE collection_id=? AND session_key=?',(gid,sid))
    def internal_groups(self,source):
        with self.connect() as db:return [dict(x) for x in db.execute('SELECT * FROM internal_groups WHERE source_app=? ORDER BY name',(source,))]
    def create_internal_group(self,source,name):
        source=str(source).strip()[:100];name=str(name).strip()
        if not source or not name or len(name)>120:raise ValueError('名称无效')
        item={'id':uuid.uuid4().hex,'source_app':source,'name':name}
        with self.connect() as db:db.execute('INSERT INTO internal_groups VALUES(:id,:source_app,:name)',item)
        return item
    def rename_internal(self,gid,name):
        name=str(name).strip()
        if not name or len(name)>120:raise ValueError('名称无效')
        with self.connect() as db:return db.execute('UPDATE internal_groups SET name=? WHERE id=?',(name,gid)).rowcount>0
    def delete_internal(self,gid):
        with self.connect() as db:return db.execute('DELETE FROM internal_groups WHERE id=?',(gid,)).rowcount>0
    def assign_internal(self,sid,gid):
        with self.connect() as db:
            session=db.execute('SELECT source_app FROM sessions WHERE id=?',(sid,)).fetchone()
            group=db.execute('SELECT source_app FROM internal_groups WHERE id=?',(gid,)).fetchone() if gid else None
            if not session or (gid and (not group or group['source_app']!=session['source_app'])):raise ValueError('会话或分组不匹配')
            db.execute('INSERT INTO session_classification(session_key,internal_group_id) VALUES(?,?) ON CONFLICT(session_key) DO UPDATE SET internal_group_id=excluded.internal_group_id',(sid,gid))
    def sync_setting(self):
        with self.connect() as db:row=db.execute("SELECT value_json FROM preferences WHERE name='local_history_enabled'").fetchone()
        return bool(json.loads(row[0])) if row else False
    def set_sync_setting(self,enabled):
        if type(enabled) is not bool:raise ValueError('无效开关')
        with self.connect() as db:db.execute("INSERT OR REPLACE INTO preferences VALUES('local_history_enabled',?)",(json.dumps(enabled),))
    def create_checkin(self,name,url,reminder):
        name=str(name).strip();url=str(url).strip();reminder=str(reminder)
        parsed=urlsplit(url)
        if not name or len(name)>100 or parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password or not __import__('re').fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',reminder): raise ValueError('签到信息无效')
        item={'id':uuid.uuid4().hex,'name':name,'url':url,'reminder_time':reminder,'checked_date':None}
        with self.connect() as db:db.execute('INSERT INTO checkin_items VALUES(:id,:name,:url,:reminder_time,:checked_date)',item)
        return item
    def checkins(self,day=None):
        day=day or datetime.now().astimezone().date().isoformat()
        with self.connect() as db:return [{**dict(row),'checked':row['checked_date']==day} for row in db.execute('SELECT * FROM checkin_items ORDER BY reminder_time,name')]
    def toggle_checkin(self,item_id,day=None):
        day=day or datetime.now().astimezone().date().isoformat()
        with self.connect() as db:
            row=db.execute('SELECT checked_date FROM checkin_items WHERE id=?',(item_id,)).fetchone()
            if not row: return False
            db.execute('UPDATE checkin_items SET checked_date=? WHERE id=?',(None if row['checked_date']==day else day,item_id));return True
    def delete_checkin(self,item_id):
        with self.connect() as db:return db.execute('DELETE FROM checkin_items WHERE id=?',(item_id,)).rowcount>0
    def voice(self):
        with self.connect() as db:row=db.execute('SELECT value_json FROM preferences WHERE name=?',('voice',)).fetchone()
        return json.loads(row['value_json']) if row else {'enabled':False,'style':'bridge','template':''}
    def save_voice(self,data):
        if not isinstance(data,dict) or type(data.get('enabled')) is not bool or data.get('style') not in ('bridge','fun','brief','custom') or not isinstance(data.get('template',''),str) or len(data.get('template',''))>200: raise ValueError('语音设置无效')
        result={'enabled':data['enabled'],'style':data['style'],'template':data.get('template','')}
        with self.connect() as db:db.execute('INSERT OR REPLACE INTO preferences VALUES(?,?)',('voice',json.dumps(result,ensure_ascii=False)))
        return result
