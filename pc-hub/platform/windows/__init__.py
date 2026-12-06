from pathlib import Path
import string
import asyncio, threading
from core.safe_log import log

def common_directories():
    home = Path.home()
    return {x: home / y for x, y in [('desktop', 'Desktop'), ('documents', 'Documents'), ('downloads', 'Downloads')]}
def drives(): return [Path(c + ':/') for c in string.ascii_uppercase if Path(c + ':/').exists()]

from ..base import Platform
from core.config import normalize_apps
from .notifications import NotificationListener
from .desktop_control import DesktopControl
from .running_apps import scan_running_apps
class WindowsPlatform(Platform):
    def __init__(self, config):
        self.config=config;self.control=DesktopControl(config);self.listener=NotificationListener([x['label'] for x in normalize_apps(config.get('applications',[]))])
    async def watch_notifications(self, callback):
        main_loop=asyncio.get_running_loop();ready=threading.Event();holder={}
        def worker():
            async def run():
                loop=asyncio.get_running_loop();holder['loop']=loop;holder['task']=asyncio.current_task();ready.set()
                async def relay(data):
                    future=asyncio.run_coroutine_threadsafe(callback(data),main_loop)
                    await asyncio.wrap_future(future)
                await self.listener.listen(relay)
            try:asyncio.run(run())
            except asyncio.CancelledError:pass
            except Exception as exc:log('notification_worker',exc)
            finally:ready.set()
        task=asyncio.create_task(asyncio.to_thread(worker))
        try:await task
        except asyncio.CancelledError:
            if ready.is_set() and holder.get('loop') and holder.get('task'):
                try:holder['loop'].call_soon_threadsafe(holder['task'].cancel)
                except RuntimeError:pass
            raise
    def validate_capabilities(self, config):
        if config.get('enabled'):
            import psutil, win32gui, win32process, win32clipboard, win32con, pywinauto
        if config.get('notifications_enabled'):
            import winrt.windows.applicationmodel
            from winrt.windows.ui.notifications.management import UserNotificationListener
            from winrt.windows.ui.notifications import NotificationKinds
    def read_window(self): return self.control.discover()
    def scan_running_apps(self): return scan_running_apps()
    def attach_clipboard(self, paths): return self.control.attach_clipboard(paths)
    def send_reply(self, session_id, text, paths): return self.control.send_reply(session_id,text,paths)
