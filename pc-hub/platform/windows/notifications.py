import asyncio, re

class NotificationListener:
    def __init__(self, whitelist):
        self.whitelist=list(whitelist);self.status='未启用';self.seen=set()
    def match(self, name):
        folded=name.casefold()
        return next((x for x in self.whitelist if re.sub(r'（[^）]*）$','',x).strip().casefold()==folded),None)
    async def listen(self, callback):
        try:
            from winrt.windows.ui.notifications.management import UserNotificationListener, UserNotificationListenerAccessStatus
            from winrt.windows.ui.notifications import NotificationKinds, KnownNotificationBindings
            import winrt.windows.applicationmodel
        except ImportError:
            self.status='通知监听不可用：请安装可选 WinRT 依赖，并确认通知访问权限和应用包能力';print(self.status,flush=True);return
        try:
            listener=UserNotificationListener.current
            self.status='正在检查通知访问权限'
            access=listener.get_access_status()
            if access != UserNotificationListenerAccessStatus.ALLOWED:
                access=await listener.request_access_async()
            if access != UserNotificationListenerAccessStatus.ALLOWED:
                self.status='通知访问未授权：请在 Windows 隐私设置中允许通知访问，并确认应用包能力';print(self.status,flush=True);return
            self.status='通知监听已启用'
            first=True
            while True:
                if listener.get_access_status()!=UserNotificationListenerAccessStatus.ALLOWED:
                    self.status='通知访问已撤销：请在 Windows 隐私设置中重新授权';print(self.status,flush=True);return
                items=await listener.get_notifications_async(NotificationKinds.TOAST)
                ids=set()
                for item in items:
                    ids.add(item.id)
                    if first or item.id in self.seen: continue
                    name=self.match(item.app_info.display_info.display_name)
                    if not name: continue
                    binding=item.notification.visual.get_binding(KnownNotificationBindings.toast_generic)
                    parts=[x.text for x in binding.get_text_elements()] if binding else []
                    await callback({'source_app':name,'title':parts[0] if parts else name,'text':'\n'.join(parts[1:])})
                self.seen=ids;first=False
                await asyncio.sleep(2)
        except asyncio.CancelledError: raise
        except Exception:
            self.status='通知监听不可用：请检查 Windows 通知访问权限及应用包能力';print(self.status,flush=True)
