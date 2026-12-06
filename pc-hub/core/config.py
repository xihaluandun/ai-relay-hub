import copy, os, re, tempfile, math
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[2]
PRESETS = [
    {'label':'WorkBuddy（国内版）','process_name':'WorkBuddy.exe'},
    {'label':'WorkBuddy AI（国际版）','process_name':'WorkBuddy AI.exe'},
    {'label':'Cherry Studio','process_name':'Cherry Studio.exe'},
    {'label':'Antigravity','process_name':'Antigravity.exe'},
    {'label':'Claude','process_name':'Claude.exe'},
    {'label':'Cursor','process_name':'Cursor.exe'},
]
EXE_PATTERN=re.compile(r'^[^\\/:*?"<>|\x00-\x1f]{1,156}\.exe$',re.IGNORECASE)

def normalize_apps(items):
    if not isinstance(items,list): raise ValueError('软件列表格式不正确')
    if len(items)>100: raise ValueError('软件数量过多')
    result=[];seen=set()
    for item in items:
        if isinstance(item,str):
            label=item.strip(); preset=next((p for p in PRESETS if p['label'].casefold()==label.casefold() or p['process_name'].casefold()==label.casefold() or (label.casefold()=='workbuddy' and p['process_name'].casefold()=='workbuddy.exe')),None)
            proc=preset['process_name'] if preset else (label if label.lower().endswith('.exe') else label+'.exe')
            if preset: label='WorkBuddy' if label.casefold()=='workbuddy' else preset['label']
            elif label.lower().endswith('.exe'): label=label[:-4]
        elif isinstance(item,dict):
            label=item.get('label');proc=item.get('process_name')
            if not isinstance(label,str) or not isinstance(proc,str): raise ValueError('软件信息不正确')
            label=label.strip();proc=proc.strip()
        else: raise ValueError('软件信息不正确')
        if not label or len(label)>80 or any(ord(c)<32 for c in label) or '/' in label or '\\' in label or not EXE_PATTERN.fullmatch(proc): raise ValueError('软件名或进程名不正确')
        key=proc.casefold()
        if key not in seen: result.append({'label':label,'process_name':proc});seen.add(key)
    return result

def with_defaults(data):
    if not isinstance(data,dict): raise ValueError('配置文件格式不正确')
    result=copy.deepcopy(data); desktop=result.get('desktop_adapters')
    if desktop is None: desktop={};result['desktop_adapters']=desktop
    if not isinstance(desktop,dict): raise ValueError('桌面设置格式不正确')
    desktop.setdefault('enabled',False);desktop.setdefault('allow_window_focus',False)
    desktop.setdefault('notifications_enabled',False);desktop.setdefault('applications',['WorkBuddy','Cherry Studio','Claude','Antigravity'])
    desktop.setdefault('paste_delay_ms',600)
    for key in ('enabled','allow_window_focus','notifications_enabled'):
        if type(desktop[key]) is not bool: raise ValueError('桌面开关状态不正确')
    desktop['applications']=normalize_apps(desktop['applications'])
    result.setdefault('ollama_enabled',True);result.setdefault('max_upload_mb',50);result.setdefault('merge_chatgpt_codex',True)
    if type(result['merge_chatgpt_codex']) is not bool: raise ValueError('分组开关状态不正确')
    if type(result['ollama_enabled']) is not bool: raise ValueError('Ollama 开关状态不正确')
    limit=result['max_upload_mb']
    if isinstance(limit,str):
        try: limit=float(limit)
        except ValueError: raise ValueError('上传上限不正确')
        if math.isfinite(limit) and limit.is_integer(): limit=int(limit)
        result['max_upload_mb']=limit
    if type(limit) not in (int,float) or not math.isfinite(limit) or limit<=0: raise ValueError('上传上限不正确')
    return result

def read(path):
    path=Path(path)
    return yaml.safe_load(path.read_text(encoding='utf-8-sig')) or {} if path.exists() else {}

def load(): return read(ROOT/'config.yaml')

def atomic_save(path, data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=path.parent,prefix='.hub-config-',suffix='.tmp',delete=False) as f:
            temp=Path(f.name);yaml.safe_dump(data,f,allow_unicode=True,sort_keys=False);f.flush();os.fsync(f.fileno())
        os.replace(temp,path);temp=None
    finally:
        if temp is not None: temp.unlink(missing_ok=True)

def view(data):
    result=with_defaults(data);desktop=result['desktop_adapters']
    return {'desktop_enabled':desktop['enabled'],'desktop_allow_focus':desktop['allow_window_focus'],'desktop_notifications_enabled':desktop['notifications_enabled'],'desktop_apps':desktop['applications'],'desktop_presets':copy.deepcopy(PRESETS),'ollama_enabled':result['ollama_enabled'],'max_upload_mb':result['max_upload_mb']}

def update(data,values):
    if not isinstance(values,dict): raise ValueError('设置格式不正确')
    required={'desktop_enabled','desktop_allow_focus','desktop_notifications_enabled','desktop_apps','ollama_enabled','max_upload_mb'}
    if set(values)!=required: raise ValueError('设置字段不完整或包含未知字段')
    for name in ('desktop_enabled','desktop_allow_focus','desktop_notifications_enabled','ollama_enabled'):
        if type(values[name]) is not bool: raise ValueError('开关状态不正确')
    result=with_defaults(data);current_limit=result['max_upload_mb']
    requested=values['max_upload_mb']
    if type(requested) not in (int,float) or not math.isfinite(requested) or requested<=0 or (not (type(requested) is int and requested in (20,50,100)) and requested!=current_limit): raise ValueError('上传上限只能选择 20、50 或 100 MB')
    apps=normalize_apps(values['desktop_apps']);desktop=result['desktop_adapters']
    desktop.update(enabled=values['desktop_enabled'],allow_window_focus=values['desktop_allow_focus'],notifications_enabled=values['desktop_notifications_enabled'],applications=apps)
    result['ollama_enabled']=values['ollama_enabled'];result['max_upload_mb']=values['max_upload_mb']
    return result
