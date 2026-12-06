"""Windows desktop host: GUI window and optional tray; Hub runs in background."""
import os,sys,threading,time,socket,json,urllib.request,locale
from pathlib import Path
import uvicorn
from core.config import load,with_defaults
from core.safe_log import log

ROOT=Path(__file__).resolve().parents[1]

def native_text(zh,en):
    language=(locale.getlocale()[0] or '').lower()
    return zh if language.startswith('zh') else en

def healthy(port):
    try:
        with urllib.request.urlopen('http://127.0.0.1:'+str(port)+'/api/health',timeout=.5) as r:
            value=json.load(r);return value.get('ok') is True and value.get('app')=='ai-relay-hub'
    except Exception:return False

def focus_existing():
    if os.name!='nt':return False
    import ctypes
    user=ctypes.windll.user32
    user.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p];user.FindWindowW.restype=ctypes.c_void_p
    user.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int];user.SetForegroundWindow.argtypes=[ctypes.c_void_p]
    hwnd=user.FindWindowW(None,'灵枢台（AI Relay Hub）')
    if hwnd:user.ShowWindow(hwnd,9);user.SetForegroundWindow(hwnd);return True
    return False

def port_busy(port):
    try:
        with socket.socket() as sock:sock.bind(('127.0.0.1',port));return False
    except OSError:return True

def main():
    log('desktop_launch')
    config=with_defaults(load());port=int(config.get('port',8765))
    if healthy(port) and focus_existing():log('existing_focused');return 0
    try:
        import webview,pystray
        from PIL import Image,ImageDraw
    except ImportError as exc:
        log('dependency_missing',exc)
        import ctypes
        name=exc.name if exc.name in ('webview','pystray','PIL','uvicorn','fastapi') else '桌面依赖'
        ctypes.windll.user32.MessageBoxW(0,native_text('缺少 '+name+'，请安装桌面界面依赖。','Missing '+name+'. Install the desktop dependencies.'),'灵枢台（AI Relay Hub）',0x10)
        return 1
    server=uvicorn.Server(uvicorn.Config('main:app',host='0.0.0.0',port=port,log_level='warning',access_log=False))
    reused=healthy(port);thread=None
    if reused and focus_existing():log('existing_focused');return 0
    if not reused and port_busy(port):
        for _ in range(10):
            time.sleep(.2)
            if healthy(port):reused=True;break
        if reused and focus_existing():log('existing_focused');return 0
    if not reused and port_busy(port):
        log('port_busy');import ctypes
        ctypes.windll.user32.MessageBoxW(0,native_text(f'端口 {port} 已被其他程序占用，可在配置中更换端口。',f'Port {port} is in use. Choose a different port in the configuration.'),'灵枢台（AI Relay Hub）',0x10);return 1
    if not reused:
        def run_server():
            try:server.run()
            except BaseException as exc:log('server_start_failure',exc)
        thread=threading.Thread(target=run_server,daemon=True);thread.start()
    deadline=time.monotonic()+20
    while not reused and not server.started and thread.is_alive() and time.monotonic()<deadline:
        reused=healthy(port);time.sleep(.2)
    if not reused and not server.started:
        import ctypes
        log('server_not_ready');ctypes.windll.user32.MessageBoxW(0,native_text('服务未能就绪，请检查依赖及运行日志。','The service did not become ready. Check the dependencies and log.'),'灵枢台（AI Relay Hub）',0x10)
        server.should_exit=True;return 1
    window=webview.create_window('灵枢台（AI Relay Hub）',f'http://127.0.0.1:{port}/admin',width=1280,height=820,min_size=(900,600))
    image=Image.new('RGBA',(64,64),(7,11,20,255));draw=ImageDraw.Draw(image);draw.ellipse((9,9,55,55),outline=(34,211,238),width=4);draw.text((23,20),'AI',fill=(241,245,249))
    exiting=threading.Event()
    def show(icon=None,item=None):window.show();window.restore()
    def update(icon=None,item=None):
        try:webview.windows[0].evaluate_js("document.getElementById('checkUpdate')?.click()")
        except Exception:pass
        show()
    def quit_app(icon=None,item=None):
        exiting.set();server.should_exit=True
        if icon:icon.stop()
        window.destroy()
    tray=pystray.Icon('灵枢台（AI Relay Hub）',image,'灵枢台（AI Relay Hub）',menu=pystray.Menu(pystray.MenuItem(native_text('打开主界面','Open window'),show,default=True),pystray.MenuItem(native_text('检查更新','Check for updates'),update),pystray.MenuItem(native_text('完全退出','Quit'),quit_app)))
    def close():
        if exiting.is_set():return True
        window.hide();return False
    window.events.closing+=close
    threading.Thread(target=tray.run,daemon=True).start()
    try:webview.start()
    finally:exiting.set();server.should_exit=True;tray.stop();thread and thread.join(timeout=5)
    return 0
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception as exc:
        log('gui_start_failure',exc)
        import ctypes
        ctypes.windll.user32.MessageBoxW(0,native_text('桌面界面初始化失败，请检查 WebView 组件及运行日志。','Desktop initialization failed. Check WebView and the log.'),'灵枢台（AI Relay Hub）',0x10)
        raise SystemExit(1)
