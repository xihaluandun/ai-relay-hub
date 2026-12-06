import asyncio, io, ipaddress, json, time, mimetypes, uuid, os, hashlib, sys
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, Depends
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
import qrcode
from core.config import ROOT, load, read as read_config, with_defaults, atomic_save, view as settings_view, update as settings_update
from core.auth import Auth
from core.files import Files
from core.network import addresses, advertise
from core.events import Manager, event
from core.queue import SessionQueue
from core.extension_sync import sync_extension
from core.safe_log import log
from core.tunnel import Tunnel
from core.desktop_helpers import browsers, check_update
from adapters.mock_adapter import MockAdapter
from adapters.ollama_adapter import OllamaAdapter
from core.secrets_store import Secrets
from core.platform_loader import load_windows
from adapters.desktop_ui import DesktopAdapter
from core.storage import Storage, session_key, project_leaf
from core.feature_api import create_router
from adapters.local_history import synchronize

config=with_defaults(load()); auth=Auth(ROOT); files=Files(ROOT,config); manager=Manager(); secrets_store=Secrets(ROOT)
settings_path=ROOT/'config.yaml'
storage_path=ROOT/'data'/'relay_hub.db'
storage=None
tunnel=None
pair_failures = {}
extension_connections = set()
extension_sessions = {}
hook_waiters = {}
reply_waiters = {}
REPLY_TIMEOUT_SECONDS = 30
EXTENSION_VERSION='0.1.0'
extension_version=None
last_extension_reload=0
WINDOWS_AVAILABLE = os.name=='nt'
desktop_backend = None
desktop_adapter = None
desktop_status = '桌面适配已关闭，可在管理页开启'
notification_task = None

async def apply_desktop_settings(new_desktop, prepared=None):
    global desktop_backend, desktop_adapter, desktop_status, notification_task
    old=desktop_backend
    old_config=dict(old.config) if old else {}
    need=bool(new_desktop.get('enabled') or new_desktop.get('notifications_enabled'))
    if old:
        old.config.clear();old.config.update(new_desktop)
        old.control.config=old.config
        old.listener.whitelist=[x['label'] for x in new_desktop['applications']]
    backend=old if old and need else prepared if need else None
    restart=not need or not new_desktop.get('notifications_enabled') or old is not backend or old_config.get('applications')!=new_desktop.get('applications') or not old_config.get('notifications_enabled')
    if restart and notification_task:
        notification_task.cancel()
        try: await notification_task
        except asyncio.CancelledError: pass
        except Exception: pass
        notification_task=None
    desktop_backend=backend
    desktop_adapter=DesktopAdapter(backend,manager) if backend else None
    if not need:
        desktop_status='桌面适配已关闭，可在管理页开启'
    elif not backend:
        desktop_status='桌面适配不可用：需要 Windows 及可选依赖'
    else:
        desktop_status='桌面适配已启用' if new_desktop.get('enabled') else '桌面适配已关闭'
        if not new_desktop.get('notifications_enabled'):
            backend.listener.status='通知监听已关闭'
        elif restart:
            notification_task=asyncio.create_task(backend.watch_notifications(desktop_adapter.notification))
            await asyncio.sleep(0)

def route_log(source, session, count, stage, code='-'):
    # Only fixed-stage diagnostics and validated identifiers; never print request content.
    if source not in ('gemini','grok','claude','chatgpt','mock','ollama'): source='unknown'
    if not __import__('re').fullmatch(r'(?:gemini|grok|claude|chatgpt)-tab-[0-9]+|default', session): session='invalid'
    print(f'relay source={source} session={session} attachments={count} stage={stage} code={code}', flush=True)

async def route_reply(source, session, text, paths, upload_ids, upload_names=None, draft_policy="ask"):
    count=len(paths)+len(upload_ids)
    if not extension_connections: return False,'扩展未连接','EXTENSION_OFFLINE'
    target=extension_sessions.get(session)
    if not target or target['source_app'] != source or target['socket'] not in extension_connections:
        return False,'会话未绑定到浏览器标签页，请刷新网页后重新选择','SESSION_UNBOUND'
    request_id=uuid.uuid4().hex
    future=asyncio.get_running_loop().create_future()
    reply_waiters[request_id]={'future':future,'socket':target['socket'],'session_id':session,'source_app':source}
    route_log(source,session,count,'route','DISPATCH')
    try:
        await target['socket'].send_json({'type':'send_reply','request_id':request_id,'source_app':source,'session_id':session,'text':text,'pc_file_paths':paths,'uploaded_file_ids':upload_ids,'uploaded_file_names':upload_names or [],'draft_policy':draft_policy})
        try: result=await asyncio.wait_for(future,timeout=REPLY_TIMEOUT_SECONDS)
        except asyncio.TimeoutError: return False,'扩展未在规定时间内返回执行结果，请检查网页后再重试','EXTENSION_TIMEOUT'
        code=result.get('code','UNKNOWN')
        ok=result.get('ok') is True and code == 'OK'
        messages={'OK':'网页输入框已清空，请在网页确认消息','TAB_UNBOUND':'会话未绑定到浏览器标签页','FETCH_FAILED':'附件读取失败','EDITOR_NOT_FOUND':'未找到网页输入框','EDITOR_HAS_DRAFT':'网页输入框已有未发送草稿，请先处理','DRAFT_CONFLICT':'网页输入框已有草稿，请选择处理方式','INPUT_FAILED':'网页未接受输入文字','EMPTY_REPLY':'消息和附件均为空','INJECT_FAILED':'文件注入失败或网页未确认附件，请检查网页后重试','INJECT_UNCONFIRMED':'本次附件未能确认；请检查网页并清理残留，再刷新网页后重试','ATTACHMENT_DRAFT_PRESENT':'网页已有未发送的附件，请先处理后再试','DELIVERY_IN_PROGRESS':'网页正在处理上一条发送，请稍后再试','COMPOSER_NOT_FOUND':'未找到网页输入区域','SEND_DISABLED':'发送按钮仍为禁用状态，请检查网页草稿','SEND_NOT_FOUND':'未找到发送按钮，键盘回退未确认发送','SEND_UNCONFIRMED':'已触发发送但网页未确认，请检查后再重试','DELIVERY_FAILED':'网页执行失败','EXTENSION_DISCONNECTED':'扩展连接已断开'}
        return ok,messages.get(code,'网页返回未知执行结果'),code if code in messages else 'UNKNOWN'
    except Exception:
        return False,'扩展连接已断开','EXTENSION_DISCONNECTED'
    finally:
        reply_waiters.pop(request_id,None)

async def mobile_reply(websocket, source, session, text, paths, upload_ids, client_id, upload_names=None, draft_policy="ask"):
    count=len(paths)+len(upload_ids)
    try:
        for value in paths:
            if not files.safe(value).is_file(): raise ValueError('missing')
        for value in upload_ids: files.uploaded(value)
        ok,message,code=await route_reply(source,session,text,paths,upload_ids,upload_names,draft_policy)
    except (ValueError,OSError,TypeError):
        ok,message,code=False,'附件不可访问或被安全规则拦截','ATTACHMENT_INVALID'
    route_log(source,session,count,'result',code)
    if code=='DRAFT_CONFLICT':
        send_queue.blocked.add((source,session));send_queue.blocked_owners[(source,session)]=websocket
    try:
        reply=event('reply_ack',source_app=source,session_id=session,request_id=client_id,ok=ok,attachment_count=count,summary=(f'已发送到 {source}（含 {count} 个附件）；'+message if ok else message),code=code)
        storage.record(reply,count_usage=False,unread=False);await websocket.send_json(reply)
    except Exception: pass
    return ok,code
@asynccontextmanager
async def lifespan(app):
    global desktop_backend, desktop_adapter, desktop_status, notification_task, storage, tunnel
    log('service_start')
    storage=Storage(storage_path)
    tunnel=Tunnel(ROOT,config.get("port",8765))
    manager.persist=lambda data: storage.record(data,fingerprint=data.get('fingerprint'))
    app.state.settings_lock=asyncio.Lock()
    desktop_backend=None;desktop_adapter=None;notification_task=None
    try:
        raw=read_config(settings_path) if settings_path.exists() else dict(config)
        normalized=with_defaults(raw)
        if not settings_path.exists() or normalized!=raw: atomic_save(settings_path,normalized)
        config.clear();config.update(normalized)
    except (OSError,ValueError):
        print('配置初始化失败，请检查项目配置文件及写入权限',flush=True)
    try:await asyncio.wait_for(asyncio.to_thread(sync_extension,ROOT),5)
    except Exception as exc:log('extension_sync',exc)
    try: await asyncio.wait_for(asyncio.to_thread(files.clean),5)
    except Exception as exc:log('cleanup_start',exc)
    mdns=None
    try: mdns=await asyncio.wait_for(asyncio.to_thread(advertise,dict(config)),5)
    except Exception as exc:log('mdns_start',exc)
    desktop_config=config.get('desktop_adapters',{}) or {}
    if desktop_config.get('enabled',False) or desktop_config.get('notifications_enabled',False):
        try:
            if not WINDOWS_AVAILABLE: raise RuntimeError('unsupported platform')
            backend=await asyncio.wait_for(asyncio.to_thread(load_windows,desktop_config),5)
            await apply_desktop_settings(desktop_config,backend)
        except Exception:
            desktop_backend=None;desktop_adapter=None;desktop_status='桌面适配不可用：需要 Windows 及可选依赖'
            print(desktop_status,flush=True)
    else: desktop_status='桌面适配已关闭，可在管理页开启'
    async def cleanup():
        while True:
            await asyncio.sleep(3600)
            try:await asyncio.wait_for(asyncio.to_thread(files.clean),5)
            except Exception as exc:log('cleanup_periodic',exc)
    task=asyncio.create_task(cleanup())
    yield
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass
    if notification_task:
        notification_task.cancel()
        try: await notification_task
        except asyncio.CancelledError: pass
        except Exception: pass
        notification_task=None
    if mdns:
        try:await asyncio.wait_for(asyncio.to_thread(lambda:(mdns[0].unregister_service(mdns[1]),mdns[0].close())),5)
        except Exception as exc:log('mdns_stop',exc)
    if tunnel:
        try:await asyncio.wait_for(asyncio.to_thread(tunnel.stop),6)
        except Exception as exc:log('tunnel_stop',exc)
    for pending in list(send_queue.tasks):pending.cancel()
    if send_queue.tasks:await asyncio.gather(*send_queue.tasks,return_exceptions=True)
    send_queue.items.clear();send_queue.running.clear();send_queue.blocked.clear();send_queue.blocked_owners.clear();send_queue.busy.clear()
    manager.persist=None
app=FastAPI(lifespan=lifespan)
@app.middleware('http')
async def block_remote_admin_and_hooks(request:Request,call_next):
    path=request.url.path.lower().rstrip('/') or '/'
    protected=path=='/admin' or path.startswith('/admin/') or path=='/admin.js' or path=='/api/admin' or path.startswith('/api/admin/') or path=='/api/hooks' or path.startswith('/api/hooks/')
    if protected:
        try: loopback=ipaddress.ip_address(request.client.host).is_loopback
        except (AttributeError,ValueError): loopback=False
        if not loopback or 'cf-connecting-ip' in request.headers or 'x-forwarded-for' in request.headers:
            return JSONResponse({'detail':'local access only'},status_code=403)
    return await call_next(request)
web=Path(__file__).parent/'web'
app.mount('/mobile', StaticFiles(directory=web/'mobile', html=True), name='mobile')

def local(request: Request):
    try: valid=ipaddress.ip_address(request.client.host) in (ipaddress.ip_address('127.0.0.1'), ipaddress.ip_address('::1'))
    except (ValueError, AttributeError): valid=False
    if not valid: raise HTTPException(403, 'local access only')
    origin=request.headers.get('origin')
    if origin:
        from urllib.parse import urlsplit
        u=urlsplit(origin)
        if u.hostname not in ('localhost', '127.0.0.1', '::1') or u.port != int(config.get('port',8765)): raise HTTPException(403, 'invalid origin')

def authorized(request: Request):
    h=request.headers.get('authorization','')
    if not h.startswith('Bearer ') or not auth.valid(h[7:]): raise HTTPException(401, 'authentication required')
app.include_router(create_router(lambda: storage,authorized,lambda: manager.approvals,lambda: config))

@app.get('/api/ui-languages')
def ui_languages():
    return sorted(p.stem for p in (web/'mobile'/'locales').glob('*.json') if __import__('re').fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*',p.stem))

@app.get('/api/ui-preferences', dependencies=[Depends(authorized)])
def ui_preferences(): return {'merge_chatgpt_codex': config.get('merge_chatgpt_codex', True)}
@app.get('/api/health')
def health():return {'ok':True,'app':'ai-relay-hub','version':'0.1.0'}
@app.get('/')
def index(): return FileResponse(web/'mobile'/'index.html')
@app.get('/admin')
def admin(request: Request):
    local(request); return FileResponse(web/'admin.html')

@app.get('/admin.js')
def admin_script(request: Request):
    local(request); return FileResponse(web/'admin.js',media_type='text/javascript')

@app.get('/api/admin/browsers')
def admin_browsers(request:Request):
    local(request);return browsers()
@app.post('/api/admin/open-extension-folder')
def admin_open_extension_folder(request:Request):
    local(request)
    if os.name!='nt':raise HTTPException(501,'仅支持 Windows')
    try:folder=sync_extension(ROOT)
    except Exception:raise HTTPException(503,'扩展同步失败')
    os.startfile(str(folder));return {'ok':True}
@app.get('/api/admin/check-update')
async def admin_check_update(request:Request):
    local(request);return await asyncio.to_thread(check_update,(config.get('update') or {}).get('github_repo','owner/ai-relay-hub'))
@app.get('/api/admin/tunnel')
async def admin_tunnel(request:Request):
    local(request)
    try:return await asyncio.wait_for(asyncio.to_thread(tunnel.state),3)
    except Exception as exc:log('tunnel_state',exc);return {'running':False,'url':None,'available':False,'has_token':False,'error':'隧道暂不可用'}
@app.post('/api/admin/tunnel/token')
async def admin_tunnel_token(request:Request):
    local(request)
    data=await request.json()
    try:await asyncio.wait_for(asyncio.to_thread(tunnel.save_token,data.get('token',''),data.get('public_url','')),5)
    except (ValueError,OSError):raise HTTPException(422,'配置保存失败')
    return {'ok':True}
@app.post('/api/admin/tunnel')
async def admin_tunnel_switch(request:Request):
    local(request);data=await request.json()
    if type(data.get('enabled')) is not bool:raise HTTPException(422,'无效设置')
    try:return await asyncio.wait_for(asyncio.to_thread(tunnel.start,data.get('mode','quick')) if data['enabled'] else asyncio.to_thread(tunnel.stop),8)
    except ValueError:raise HTTPException(422,'无效模式')
    except Exception as exc:log('tunnel_switch',exc);return {'running':False,'url':None,'error':'隧道暂不可用'}
@app.get('/api/remote-address',dependencies=[Depends(authorized)])
def remote_address():return {'url':tunnel.state()['url']}

@app.get('/api/admin/settings')
def admin_get_settings(request: Request):
    local(request);return settings_view(config)

@app.get('/api/admin/local-history')
def admin_local_history(request:Request):
    local(request);return {'enabled':storage.sync_setting()}

@app.post('/api/admin/local-history')
async def admin_local_history_setting(request:Request):
    local(request);data=await request.json()
    try:storage.set_sync_setting(data.get('enabled'))
    except ValueError:raise HTTPException(422,'无效设置')
    return {'enabled':storage.sync_setting()}

@app.get('/api/admin/sync-local-history')
def admin_local_history_status(request:Request):
    local(request);task=getattr(request.app.state,'history_task',None)
    return {'running':bool(task and not task.done()),'result':getattr(request.app.state,'history_result',None),'progress':getattr(request.app.state,'history_progress',None),'completed_at':getattr(request.app.state,'history_completed_at',None)}

@app.post('/api/admin/sync-local-history')
@app.post('/api/admin/local-history/sync')
async def admin_local_history_sync(request:Request):
    local(request)
    if not await asyncio.wait_for(asyncio.to_thread(storage.sync_setting),5):return {'ok':False,'status':'未启用本地历史同步'}
    if getattr(request.app.state,'history_task',None) and not request.app.state.history_task.done():return {'ok':True,'status':'同步进行中'}
    request.app.state.history_result=None;request.app.state.history_completed_at=None;request.app.state.history_progress={'current':None,'sources':{}}
    def progress(current,sources):request.app.state.history_progress={'current':current,'sources':sources}
    async def background():
        from datetime import datetime,timezone
        try:request.app.state.history_result=await asyncio.to_thread(synchronize,storage,progress=progress);log('history_done')
        except Exception as exc:request.app.state.history_result={'ok':False};log('history_failure',exc)
        finally:request.app.state.history_completed_at=datetime.now(timezone.utc).isoformat()
    request.app.state.history_task=asyncio.create_task(background());return {'ok':True,'status':'同步已开始'}

@app.get('/api/admin/voice')
def admin_voice(request: Request):
    local(request);return storage.voice()

@app.post('/api/admin/voice')
async def admin_save_voice(request: Request):
    local(request)
    try:return storage.save_voice(await request.json())
    except ValueError as exc:raise HTTPException(422,str(exc))

@app.post('/api/admin/settings')
async def admin_save_settings(request: Request):
    local(request)
    try: values=await request.json()
    except Exception: raise HTTPException(400,'无法读取设置内容')
    async with request.app.state.settings_lock:
        try:
            disk=await asyncio.wait_for(asyncio.to_thread(read_config,settings_path),5) if settings_path.exists() else dict(config)
            candidate=settings_update(disk,values)
        except ValueError as exc: raise HTTPException(422,str(exc))
        except Exception: raise HTTPException(500,'无法读取设置，请检查配置文件')
        desktop=candidate['desktop_adapters'];prepared=None
        if (desktop['enabled'] or desktop['notifications_enabled']) and not desktop_backend:
            try:
                if not WINDOWS_AVAILABLE: raise RuntimeError('unsupported')
                prepared=await asyncio.wait_for(asyncio.to_thread(load_windows,desktop),5)
            except Exception: raise HTTPException(503,'桌面适配不可用，请检查 Windows 可选依赖')
        backend_to_check=desktop_backend or prepared
        if backend_to_check and (desktop['enabled'] or desktop['notifications_enabled']):
            try: await asyncio.wait_for(asyncio.to_thread(backend_to_check.validate_capabilities,desktop),5)
            except Exception: raise HTTPException(503,'桌面功能所需组件不可用，请检查可选依赖')
        try: await asyncio.to_thread(atomic_save,settings_path,candidate)
        except OSError: raise HTTPException(500,'保存失败，请检查项目目录写入权限')
        config.clear();config.update(candidate)
        await apply_desktop_settings(config['desktop_adapters'],prepared)
        return settings_view(config)

@app.get('/api/admin/running-apps')
async def admin_running_apps(request: Request):
    local(request)
    try:
        if not WINDOWS_AVAILABLE: raise RuntimeError('unsupported')
        scanner=desktop_backend or await asyncio.wait_for(asyncio.to_thread(load_windows,{}),5)
        return await asyncio.wait_for(asyncio.to_thread(scanner.scan_running_apps),5)
    except Exception: raise HTTPException(503,'无法扫描运行中的软件，请检查 Windows 可选依赖')
@app.get('/api/admin/state')
@app.get('/api/admin/status')
def state(request: Request):
    local(request);code,remaining=auth.current(); return {'code':code,'pairing_expires_in':remaining,'extension_version':extension_version,'latest_extension_version':EXTENSION_VERSION, 'addresses':addresses(), 'devices':list(auth.devices.values()), 'port':int(config.get('port',8765)), 'extension_token': secrets_store.values['extension'], 'hook_secret': secrets_store.values['hook'], 'extension_connected':bool(extension_connections)}

@app.post('/api/admin/test-session')
async def test_session(request: Request):
    local(request); data=await request.json()
    source=str(data.get('source_app','')); session=str(data.get('session_id',''))
    ok,message,code=await route_reply(source,session,str(data.get('text',''))[:2000],[],[])
    route_log(source,session,0,'admin_result',code)
    return {'ok':ok,'message':message,'code':code}

@app.post('/api/admin/reload-extension')
async def reload_extension(request:Request):
    global last_extension_reload
    local(request)
    if not extension_connections:return {'ok':False,'message':'扩展未连接'}
    if time.monotonic()-last_extension_reload<60:return {'ok':False,'message':'请稍后再试'}
    try:await asyncio.wait_for(asyncio.to_thread(sync_extension,ROOT),5)
    except Exception as exc:log('extension_sync',exc);return {'ok':False,'message':'扩展同步失败'}
    last_extension_reload=time.monotonic()
    for ws in list(extension_connections):await ws.send_json({'type':'reload_extension','target_version':EXTENSION_VERSION})
    return {'ok':True}

@app.get('/api/admin/sessions')
def admin_sessions(request: Request):
    local(request)
    return {'connected':bool(extension_connections),'sessions':[{'source_app':v['source_app'],'session_id':k} for k,v in extension_sessions.items()]}

@app.get('/api/admin/desktop')
async def admin_desktop(request: Request):
    local(request)
    if not desktop_backend: return {'status':desktop_status,'windows':[]}
    try:windows=await asyncio.wait_for(asyncio.to_thread(desktop_backend.read_window),5)
    except Exception as exc:log('desktop_discovery',exc);return {'status':'桌面检测暂不可用','windows':[]}
    return {'status':desktop_backend.control.status,'notifications':desktop_backend.listener.status,'windows':windows}

@app.post('/api/admin/test-desktop')
async def admin_test_desktop(request: Request):
    local(request);data=await request.json()
    if not desktop_adapter: return {'ok':False,'message':'桌面适配不可用'}
    ok,code=await asyncio.to_thread(desktop_adapter.send,str(data.get('session_id','')),str(data.get('text',''))[:2000],[])
    return {'ok':ok,'message':desktop_message(code)}
@app.post('/api/admin/reset-extension')
async def reset_extension(request: Request):
    local(request); secrets_store.reset('extension')
    for connection in list(extension_connections):
        try: await connection.close(code=1008)
        except Exception: pass
    return {'ok': True}
@app.post('/api/admin/reset-hook')
def reset_hook(request: Request):
    local(request); secrets_store.reset('hook'); return {'ok': True}
@app.post('/api/admin/refresh')
def refresh(request: Request): local(request); return {'code':auth.refresh()}
@app.post('/api/admin/revoke')
async def revoke(request: Request):
    local(request); auth.revoke()
    for ws in list(manager.connections):
        try: await ws.close(code=1008)
        except Exception: pass
    return {'ok':True}
@app.get('/api/admin/qr')
def qr(request: Request, address: str):
    local(request)
    auth.current()
    if address not in [x['address'] for x in addresses()] or not auth.code: raise HTTPException(400)
    url=f"http://{address}:{int(config.get('port',8765))}/mobile/?code={auth.code}"
    image=qrcode.make(url); out=io.BytesIO(); image.save(out,format='PNG'); return Response(out.getvalue(),media_type='image/png',headers={'Cache-Control':'no-store'})
@app.post('/api/admin/mock/{kind}')
async def mock(request: Request, kind: str):
    local(request)
    if kind == 'message': e=event('message_received', title='模拟回复', markdown_text='模拟 AI 已完成回复。', can_reply=True, can_attach_file=True)
    elif kind == 'approval':
        e=event('approval_request', risk_level='high', command_preview='示例：需要人工确认的操作', actions=['approve','deny'], expires_in=300); manager.approvals[e['event_id']]=e
    else: raise HTTPException(404)
    await manager.broadcast(e); return {'ok':True}
@app.post('/api/auth/pair')
async def pair(request: Request):
    source=request.client.host; now=time.monotonic(); failures, until=pair_failures.get(source,(0,0))
    if until > now: raise HTTPException(429,'pairing temporarily locked')
    if until: failures=0
    body=await request.json(); result=auth.pair(body.get('pairing_code',''), str(body.get('device_name','手机')))
    if not result:
        failures+=1; pair_failures[source]=(failures,now+60 if failures >= 5 else 0)
        raise HTTPException(429 if failures >= 5 else 401,'invalid or expired code')
    pair_failures.pop(source,None)
    return result
@app.get('/api/files/roots', dependencies=[Depends(authorized)])
def roots(): return files.roots()
@app.get('/api/files/list', dependencies=[Depends(authorized)])
def listing(path: str, q: str=''):
    try: return files.list(path,q)
    except (OSError,ValueError): raise HTTPException(403,'path unavailable')
@app.get('/api/files/thumbnail', dependencies=[Depends(authorized)])
def thumbnail(path: str):
    try: return Response(files.thumbnail(path),media_type='image/jpeg')
    except (OSError,ValueError): raise HTTPException(403,'image unavailable')
@app.post('/api/files/upload', dependencies=[Depends(authorized)])
def upload(file: UploadFile):
    try: return files.upload(file.file, file.filename or '')
    except OverflowError: raise HTTPException(413,'upload too large')

def bridge_auth(request: Request, kind: str):
    header = request.headers.get('authorization','')
    if not header.startswith('Bearer ') or not secrets_store.valid(kind, header[7:]):
        raise HTTPException(401, 'authentication required')

@app.get('/api/sessions', dependencies=[Depends(authorized)])
async def sessions():
    result=[{'source_app':v['source_app'], 'session_id':k, 'title':v['title']} for k,v in extension_sessions.items()]
    if desktop_backend:
        try:result.extend(await asyncio.wait_for(asyncio.to_thread(desktop_backend.read_window),5))
        except Exception as exc:log('desktop_sessions',exc)
    if config.get('ollama_enabled',True): result.append({'source_app':'ollama','session_id':'default','title':'Ollama'})
    return result

def desktop_message(code):
    match=__import__('re').fullmatch(r'CLIPBOARD_(OPEN|ALLOC|LOCK|UNLOCK|EMPTY|SET|CLOSE)_(\d+)',str(code))
    if match:return '剪贴板写入失败：阶段 '+match.group(1)+'，系统错误码 '+match.group(2)
    return {'DESKTOP_DISABLED':'桌面适配未启用','FOCUS_DISABLED':'窗口聚焦未启用，请在管理页开启','WINDOW_NOT_FOUND':'桌面窗口未找到或已关闭','EDITOR_NOT_FOUND':'无法找到桌面输入框','EDITOR_HAS_DRAFT':'输入框已有草稿，请先处理','FOCUS_FAILED':'无法聚焦目标窗口','TEXT_CLIPBOARD_FAILED_AFTER_ATTACH':'附件已粘贴到输入框，文字写入失败；请在电脑上检查，避免重复粘贴','CLIPBOARD_FAILED':'剪贴板写入失败','DESKTOP_CONTROL_FAILED':'桌面窗口操作失败','DISPATCHED':'已触发桌面窗口发送，请检查目标应用'}.get(code,'桌面操作失败')

@app.post('/api/history/open',dependencies=[Depends(authorized)])
async def open_web_history(request:Request):
    data=await request.json();source=str(data.get('source_app',''));session=str(data.get('session_id',''));url=storage.web_history_url(source,session)
    target=next((v for v in extension_sessions.values() if v['source_app']==source),None)
    if not target or not url:raise HTTPException(404,'网页标签页未连接')
    await target['socket'].send_json({'type':'open_history','source_app':source,'session_id':session,'url':url})
    return {'ok':True}

@app.post('/api/history/sync',dependencies=[Depends(authorized)])
async def sync_history(request: Request):
    data=await request.json();source=str(data.get('source_app',''));session=str(data.get('session_id',''))
    target=extension_sessions.get(session)
    if not target or target['source_app']!=source: raise HTTPException(409,'网页会话未连接')
    try: await target['socket'].send_json({'type':'sync_history','source_app':source,'session_id':session})
    except Exception: raise HTTPException(503,'扩展连接不可用')
    return {'ok':True}

def safe_media(items):
    from urllib.parse import urlsplit, urlunsplit
    result=[]
    for item in items[:20] if isinstance(items,list) else []:
        if not isinstance(item,dict): continue
        url=str(item.get('url',''))[:4000];kind=item.get('type')
        if kind not in ('image','video','link'): continue
        try:
            parsed=urlsplit(url)
            if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password: continue
            # Signed query strings can contain access credentials; never persist them.
            clean=urlunsplit((parsed.scheme,parsed.netloc,parsed.path,'',''))
            result.append({'type':kind,'url':clean})
        except ValueError: continue
    return result

def history_fingerprint(source,session,direction,index,text,media):
    identity=json.dumps([source,session,direction,index,text,media],ensure_ascii=False,sort_keys=True)
    return hashlib.sha256(identity.encode('utf-8')).hexdigest()

async def desktop_reply(websocket,source,session,text,paths,upload_ids,client_id):
    count=len(paths)+len(upload_ids)
    try:
        if not desktop_adapter: ok,code=False,'DESKTOP_DISABLED'
        else:
            windows=await asyncio.to_thread(desktop_backend.read_window)
            if not any(w['source_app']==source and w['session_id']==session for w in windows): ok,code=False,'WINDOW_NOT_FOUND'
            else:
                checked=[]
                for value in paths:
                    p=files.safe(value)
                    if not p.is_file(): raise ValueError('missing')
                    checked.append(p)
                for value in upload_ids: checked.append(files.uploaded(value))
                ok,code=await asyncio.to_thread(desktop_adapter.send,session,text,checked)
    except (ValueError,OSError,TypeError): ok,code=False,'ATTACHMENT_INVALID'
    message='附件不可访问或被安全规则拦截' if code=='ATTACHMENT_INVALID' else desktop_message(code)
    try:
        reply=event('reply_ack',source_app=source,session_id=session,request_id=client_id,ok=ok,attachment_count=count,summary=message,code=code)
        storage.record(reply,count_usage=False,unread=False);await websocket.send_json(reply)
    except Exception: pass
    return ok,code

@app.get('/api/extension/file-blob')
def extension_file(request: Request, path: str = '', file_id: str = ''):
    bridge_auth(request,'extension')
    try:
        if bool(path) == bool(file_id): raise ValueError('select one file')
        p=files.uploaded(file_id) if file_id else files.safe(path)
        if not p.is_file(): raise ValueError('not a file')
        return FileResponse(p, media_type=mimetypes.guess_type(p.name)[0] or 'application/octet-stream', filename=p.name)
    except (ValueError,OSError): raise HTTPException(403,'file unavailable')

@app.post('/api/hooks/event')
async def hook_event(request: Request):
    local(request); bridge_auth(request,'hook'); data=await request.json()
    source=str(data.get('source_app','generic'))[:80]; name=str(data.get('event',''))
    kind='message_received' if name in ('Stop','PostInvocation') else 'status_update'
    common=dict(source_app=source,session_id=str(data.get('session_id','default'))[:100])
    if data.get('project_name') or data.get('cwd'):
        storage.assign_project(source,common['session_id'],data.get('project_name') or data.get('cwd'))
    if kind=='message_received':
        e=event(kind,**common,title='Hook 通知',markdown_text=str(data.get('message',''))[:20000],can_reply=False,can_attach_file=False)
    else: e=event(kind,**common,status='running',summary=name[:200])
    await manager.broadcast(e); return {'ok':True}

@app.post('/api/hooks/approval')
async def hook_approval(request: Request):
    local(request); bridge_auth(request,'hook'); data=await request.json()
    timeout=max(0.01,min(float(config.get('hook_approval_timeout_seconds',120)),600))
    e=event('approval_request',source_app=str(data.get('source_app','generic'))[:80],session_id=str(data.get('session_id','default'))[:100],risk_level='high',command_preview=str(data.get('tool_name',''))[:200]+'\n'+str(data.get('command_preview',''))[:5000],actions=['approve','deny'],expires_in=timeout)
    if data.get('project_name') or data.get('cwd'):
        storage.assign_project(e['source_app'],e['session_id'],data.get('project_name') or data.get('cwd'))
    waiter=asyncio.get_running_loop().create_future(); hook_waiters[e['event_id']]=waiter; manager.approvals[e['event_id']]=e
    try:
        await manager.broadcast(e)
        try: decision=await asyncio.wait_for(waiter, timeout)
        except asyncio.TimeoutError: decision='deny'
        return {'decision': decision}
    finally:
        hook_waiters.pop(e['event_id'],None); manager.approvals.pop(e['event_id'],None)

@app.websocket('/api/extension/ws')
async def extension_ws(websocket: WebSocket):
    global extension_version,last_extension_reload
    token=websocket.query_params.get('token','')
    websocket.scope['query_string']=b''
    if not secrets_store.valid('extension',token):
        await websocket.send_denial_response(JSONResponse({'detail':'authentication required'},status_code=401)); return
    await websocket.accept()
    stale=list(extension_connections)
    extension_connections.clear(); extension_sessions.clear(); extension_connections.add(websocket)
    for old in stale:
        for pending in list(reply_waiters.values()):
            if pending['socket'] is old and not pending['future'].done(): pending['future'].set_result({'ok':False,'code':'EXTENSION_DISCONNECTED'})
        try: await old.close(code=1008,reason='connection replaced')
        except Exception: pass
    try:
        while True:
            data=await websocket.receive_json()
            if not secrets_store.valid('extension',token): await websocket.close(code=1008); break
            kind=data.get('type'); session=str(data.get('session_id',''))[:100]; source=data.get('source_app')
            if kind=='hello':
                version=str(data.get('extension_version',''))[:32];extension_version=version
                def parts(v):
                    try:return tuple(int(x) for x in v.split('.'))
                    except ValueError:return ()
                if parts(version)<parts(EXTENSION_VERSION) and time.monotonic()-last_extension_reload>=60:
                    try:await asyncio.wait_for(asyncio.to_thread(sync_extension,ROOT),5)
                    except Exception as exc:log('extension_sync',exc)
                    last_extension_reload=time.monotonic();await websocket.send_json({'type':'reload_extension','target_version':EXTENSION_VERSION})
                continue
            if kind=='ping': await websocket.send_json({'type':'pong'}); continue
            if kind=='reply_result':
                pending=reply_waiters.get(str(data.get('request_id','')))
                if pending and pending['socket'] is websocket and pending['source_app']==source and pending['session_id']==session and not pending['future'].done():
                    pending['future'].set_result({'ok':data.get('ok') is True,'code':str(data.get('code','UNKNOWN'))})
                continue
            if kind=='register' and source in ('gemini','grok','claude','chatgpt') and __import__('re').fullmatch(source+r'-(?:tab-[0-9]+|web-[a-f0-9]{32})',session):
                extension_sessions[session]={'socket':websocket,'source_app':source,'title':str(data.get('title',''))[:200]}
                storage.ensure_session(source,session,str(data.get('title',''))[:200])
            elif kind=='unregister' and session in extension_sessions and extension_sessions[session]['socket'] is websocket:
                extension_sessions.pop(session,None)
            elif session in extension_sessions and extension_sessions[session]['socket'] is websocket and source==extension_sessions[session]['source_app']:
                if kind=='status_update':
                    await manager.broadcast(event(kind,source_app=source,session_id=session,status=data.get('status','idle'),summary=str(data.get('summary',''))[:500]))
                elif kind=='message_received':
                    text=str(data.get('markdown_text',''))[:100000];media=safe_media(data.get('media'));index=data.get('history_index')
                    fingerprint=history_fingerprint(source,session,'incoming',index,text,media) if type(index) is int and index>=0 else None
                    await manager.broadcast(event(kind,source_app=source,session_id=session,title=str(data.get('title',''))[:200],markdown_text=text,media=media,fingerprint=fingerprint,can_reply=True,can_attach_file=True))
                elif kind=='history_catalog':
                    from urllib.parse import urlsplit,urlunsplit
                    allowed={'gemini':('gemini.google.com','/app/'),'grok':('grok.com','/c/'),'claude':('claude.ai','/chat/'),'chatgpt':('chatgpt.com','/c/')}
                    host,prefix=allowed[source]
                    catalog=data.get('items',[]);catalog=catalog if isinstance(catalog,list) else []
                    for item in catalog[:500]:
                        if not isinstance(item,dict):continue
                        try:
                            u=urlsplit(str(item.get('url','')));port=u.port
                        except ValueError:continue
                        if u.scheme!='https' or u.hostname!=host or not u.path.startswith(prefix) or u.username or u.password or port not in (None,443):continue
                        url=urlunsplit(('https',host,u.path,'',''));webid=source+'-web-'+hashlib.sha256(url.encode()).hexdigest()[:32]
                        storage.add_web_history(source,webid,str(item.get('title',''))[:200],url)
                elif kind=='history_batch':
                    items=data.get('messages',[]);added=0
                    for index,item in enumerate(items[:2000] if isinstance(items,list) else []):
                        if not isinstance(item,dict) or item.get('direction') not in ('incoming','outgoing'):continue
                        text=str(item.get('markdown_text',''))[:100000];direction=item['direction'];media=safe_media(item.get('media'))
                        if not text and not media:continue
                        fingerprint=history_fingerprint(source,session,direction,index,text,media)
                        historic={'type':'message_received' if direction=='incoming' else 'send_reply','event_id':'history-'+fingerprint,'source_app':source,'session_id':session,'title':extension_sessions[session]['title'],'markdown_text':text,'media':media,'can_reply':True,'can_attach_file':True}
                        added+=int(storage.record(historic,direction=direction,fingerprint=fingerprint,count_usage=False,unread=False))
                    await manager.broadcast(event('history_synced',source_app=source,session_id=session,summary='网页历史已同步',count=added))
    except WebSocketDisconnect: pass
    finally:
        extension_connections.discard(websocket)
        if not extension_connections:extension_version=None
        for key in [k for k,v in extension_sessions.items() if v['socket'] is websocket]: extension_sessions.pop(key,None)
        for pending in list(reply_waiters.values()):
            if pending['socket'] is websocket and not pending['future'].done(): pending['future'].set_result({'ok':False,'code':'EXTENSION_DISCONNECTED'})

async def queue_notify(websocket,data):
    try:await websocket.send_json(data)
    except Exception:pass

async def dispatch_reply(websocket,data):
    source=str(data.get('source_app','mock'))[:100];session=str(data.get('session_id','default'))[:200];text=str(data.get('text',''))
    paths=data.get('pc_file_paths',[]);uploads=data.get('uploaded_file_ids',[]);names=data.get('uploaded_file_names',[])
    if not isinstance(paths,list) or not isinstance(uploads,list):paths=[''];uploads=[]
    if not isinstance(names,list):names=[]
    attachment_names=[{'name':str(x).replace('\\','/').split('/')[-1][:200]} for x in paths+names if isinstance(x,str)]
    sent=event('send_reply',source_app=source,session_id=session,markdown_text=text,attachments=attachment_names,request_id=str(data.get('request_id',''))[:64])
    storage.record(sent,direction='outgoing',unread=False)
    if session.startswith('desktop-'):
        key=(source,session);send_queue.running.add(key)
        ok,code=await desktop_reply(websocket,source,session,text,paths,uploads,str(data.get('request_id',''))[:64])
        if not ok:send_queue.running.discard(key)
        return code
    if source in ('gemini','grok','claude','chatgpt'):
        key=(source,session);send_queue.running.add(key)
        ok,code=await mobile_reply(websocket,source,session,text,paths,uploads,str(data.get('request_id',''))[:64],names,data.get('draft_policy','ask'))
        if not ok:send_queue.running.discard(key)
        return code
    try:
        if source=='ollama' and not config.get('ollama_enabled',True):
            await websocket.send_json(event('status_update',source_app=source,session_id=session,status='error',summary='本地 Ollama 对话已关闭，可在电脑管理页开启'));return
        attachments=[]
        for value in paths:
            p=files.safe(value)
            if not p.is_file():raise ValueError('missing')
            attachments.append(p.name+' ('+str(p.stat().st_size)+' bytes)')
        for value in uploads:
            p=files.uploaded(value);attachments.append(p.name+' ('+str(p.stat().st_size)+' bytes)')
        if source not in ('mock','ollama'):raise ValueError('unknown')
        adapter=MockAdapter() if source=='mock' else OllamaAdapter(config)
        reply=await adapter.reply(text,attachments)
        response=event('message_received',source_app=source,session_id=session,title='回复',markdown_text=reply,can_reply=True,can_attach_file=True)
        storage.record(response);await websocket.send_json(response)
    except (ValueError,OSError,TypeError):await websocket.send_json(event('status_update',source_app=source,session_id=session,status='error',summary='附件或会话无效'))

send_queue=SessionQueue(dispatch_reply,queue_notify)
manager.observe=send_queue.observe

@app.websocket('/ws')
async def ws(websocket: WebSocket):
    token=websocket.query_params.get('token','')
    websocket.scope['query_string']=b''
    if not auth.valid(token):
        await websocket.send_denial_response(JSONResponse({'detail':'authentication required'},status_code=401)); return
    await websocket.accept(); manager.connections.add(websocket)
    try:
        while True:
            data=await websocket.receive_json()
            if not auth.valid(token): await websocket.close(code=1008); break
            if data.get('type')=='approval_decision':
                decision=data.get('decision'); pending=manager.approvals.get(data.get('event_id'))
                if pending and decision in ('approve','deny'):
                    manager.approvals.pop(data.get('event_id'),None)
                    waiter=hook_waiters.get(pending['event_id'])
                    if waiter and not waiter.done(): waiter.set_result(decision)
                    print('Approval decision recorded:', decision, flush=True)
                    await manager.broadcast(event('status_update', source_app=pending['source_app'], session_id=pending['session_id'], status='idle', summary='审批已处理：'+decision, approval_event_id=pending['event_id'], decision=decision))
            elif data.get('type')=='send_reply':
                source=str(data.get('source_app','mock'))[:100];session=str(data.get('session_id','default'))[:200]
                if data.get('draft_policy','ask') not in ('ask','replace','append'):continue
                await send_queue.enqueue((source,session),websocket,data)
            elif data.get('type')=='queue_cancel':
                key=(str(data.get('source_app','')),str(data.get('session_id','')));removed=await send_queue.cancel(key,websocket,str(data.get('request_id','')))
                await websocket.send_json({'type':'queue_cancelled','source_app':key[0],'session_id':key[1],'request_id':data.get('request_id',''),'ok':removed})
            elif data.get('type')=='queue_skip_conflict':
                key=(str(data.get('source_app','')),str(data.get('session_id','')))
                if send_queue.blocked_owners.get(key) is websocket:send_queue.blocked.discard(key);send_queue.blocked_owners.pop(key,None);send_queue.kick(key)
            elif data.get('type')=='queue_try':
                key=(str(data.get('source_app','')),str(data.get('session_id','')));send_queue.running.discard(key);send_queue.kick(key,force=True)
    except WebSocketDisconnect: pass
    finally:
        manager.connections.discard(websocket)
        await send_queue.disconnect(websocket)
