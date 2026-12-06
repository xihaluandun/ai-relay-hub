from core.events import event
from core.config import normalize_apps
import asyncio
class DesktopAdapter:
    def __init__(self, backend, manager): self.backend=backend;self.manager=manager
    async def notification(self, data):
        source=data['source_app']
        if not self.backend.config.get('notifications_enabled',True): return
        if source.casefold() not in [x['label'].casefold() for x in normalize_apps(self.backend.config.get('applications',[]))]: return
        sessions=[x for x in await asyncio.to_thread(self.backend.read_window) if x['source_app']==source]
        if not self.backend.config.get('notifications_enabled',True) or source.casefold() not in [x['label'].casefold() for x in normalize_apps(self.backend.config.get('applications',[]))]: return
        session=sessions[0]['session_id'] if len(sessions)==1 else 'desktop-notification'
        await self.manager.broadcast(event('message_received',source_app=source,session_id=session,title=data.get('title',source),markdown_text=data.get('text',''),can_reply=len(sessions)==1,can_attach_file=len(sessions)==1))
    def send(self, session_id, text, paths): return self.backend.send_reply(session_id,text,paths)
