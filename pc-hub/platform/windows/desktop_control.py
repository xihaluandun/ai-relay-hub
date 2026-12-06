import re, struct, time
from core.config import normalize_apps
from .clipboard import put_files, put_text, ClipboardError

def canonical(value): return re.sub(r'[\W_]+','',value.casefold(),flags=re.UNICODE)
class DesktopControl:
    def __init__(self, config): self.config=config;self.windows={};self.status='未检测'
    def discover(self):
        if not self.config.get('enabled',False): self.windows={};self.status='桌面适配已关闭';return []
        try:
            import psutil
            import win32gui, win32process
            found={}
            def collect(handle, _):
                try:
                    if not win32gui.IsWindowVisible(handle): return True
                    pid=int(win32process.GetWindowThreadProcessId(handle)[1])
                    proc=psutil.Process(pid).name()
                    # Match executable names; window captions may contain private conversations.
                    candidate=proc.casefold()
                    entry=next((x for x in normalize_apps(self.config.get('applications',[])) if x['process_name'].casefold()==candidate),None)
                    app=entry['label'] if entry else None
                    if not app: return True
                    key='desktop-'+str(handle)+'-'+str(pid)
                    found[key]={'source_app':app,'session_id':key,'title':app+' 窗口 '+str(handle),'handle':handle,'pid':pid,'process_name':proc}
                except Exception: pass
                return True
            win32gui.EnumWindows(collect,None)
            self.windows=found;self.status='桌面窗口检测可用'
        except Exception:
            self.windows={};self.status='桌面控制不可用：请安装可选 Windows 依赖'
        return [self.public(x) for x in self.windows.values()]
    @staticmethod
    def public(entry): return {k:entry[k] for k in ('source_app','session_id','title')}
    def _set_clipboard(self, fmt, payload):
        import win32gui
        owner=win32gui.CreateWindowEx(0,'STATIC','',0,0,0,0,0,0,0,0,None)
        try: put_text(payload,owner)
        finally: win32gui.DestroyWindow(owner)
    def attach_clipboard(self, paths):
        import win32gui
        owner=win32gui.CreateWindowEx(0,'STATIC','',0,0,0,0,0,0,0,0,None)
        try: put_files(paths,owner)
        finally: win32gui.DestroyWindow(owner)
    def send_reply(self, session_id, text, paths):
        if not self.config.get('enabled',False): return False,'DESKTOP_DISABLED'
        if not self.config.get('allow_window_focus',False): return False,'FOCUS_DISABLED'
        self.discover();entry=self.windows.get(session_id)
        if not entry: return False,'WINDOW_NOT_FOUND'
        try:
            import win32gui, win32process, win32con
            from pywinauto import Desktop, keyboard
            if not win32gui.IsWindow(entry['handle']) or win32process.GetWindowThreadProcessId(entry['handle'])[1]!=entry['pid']: return False,'WINDOW_NOT_FOUND'
            def allowed():
                if not self.config.get('enabled',False) or not self.config.get('allow_window_focus',False): return False
                return any(x['process_name'].casefold()==entry.get('process_name','').casefold() for x in normalize_apps(self.config.get('applications',[])))
            if not allowed(): return False,'FOCUS_DISABLED'
            window=Desktop(backend='uia').window(handle=entry['handle']);window.set_focus()
            candidates=[x for x in window.descendants(control_type='Edit') if x.is_visible() and x.is_enabled()]
            if not candidates: return False,'EDITOR_NOT_FOUND'
            editor=candidates[-1]
            if (editor.window_text() or '').strip(): return False,'EDITOR_HAS_DRAFT'
            if not allowed(): return False,'FOCUS_DISABLED'
            editor.set_focus()
            def active(): return allowed() and win32gui.GetAncestor(win32gui.GetForegroundWindow(),2)==entry['handle']
            if not active(): return False,'FOCUS_FAILED'
            if paths:
                try: self.attach_clipboard(paths)
                except ClipboardError as error:
                    print('clipboard stage='+error.stage+' win32='+str(error.code),flush=True)
                    return False,error.error_code
                except Exception: return False,'TEXT_CLIPBOARD_FAILED_AFTER_ATTACH' if paths else 'CLIPBOARD_FAILED'
                if not active(): return False,'FOCUS_FAILED'
                keyboard.send_keys('^v');time.sleep(float(self.config.get('paste_delay_ms',600))/1000)
                if not active(): return False,'FOCUS_FAILED'
            if text:
                if paths: time.sleep(.3)
                try:
                    self._set_clipboard(win32con.CF_UNICODETEXT,text)
                except Exception: return False,'TEXT_CLIPBOARD_FAILED_AFTER_ATTACH' if paths else 'CLIPBOARD_FAILED'
                if not active(): return False,'FOCUS_FAILED'
                keyboard.send_keys('^v')
            if not active(): return False,'FOCUS_FAILED'
            keyboard.send_keys('{ENTER}')
            return True,'DISPATCHED'
        except Exception: return False,'DESKTOP_CONTROL_FAILED'
