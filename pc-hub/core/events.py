import uuid
from datetime import datetime, timezone

def event(kind, source_app='mock', session_id='default', **kwargs):
    return dict(type=kind, event_id=uuid.uuid4().hex, source_app=source_app, session_id=session_id, timestamp=datetime.now(timezone.utc).isoformat(), **kwargs)
class Manager:
    def __init__(self): self.connections = set(); self.approvals = {}; self.persist = None; self.observe = None
    async def broadcast(self, data):
        if self.observe: await self.observe(data)
        if self.persist and data.get('type') in ('message_received','approval_request','reply_ack'):
            if self.persist(data) is False: return
        for ws in list(self.connections):
            try: await ws.send_json(data)
            except Exception: self.connections.discard(ws)
