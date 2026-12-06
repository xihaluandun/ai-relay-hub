"""In-memory, per-session ordered dispatcher."""
import asyncio
from collections import defaultdict, deque

class SessionQueue:
    def __init__(self, dispatch, notify):
        self.dispatch=dispatch;self.notify=notify;self.items=defaultdict(deque);self.running=set();self.busy=set();self.blocked=set();self.blocked_owners={};self.tasks=set()
    async def enqueue(self,key,owner,data):
        if key in self.blocked and data.get('draft_policy') in ('replace','append'):
            if self.blocked_owners.get(key) is owner:
                self.blocked.discard(key);self.blocked_owners.pop(key,None);self.items[key].appendleft((owner,data))
            else:self.items[key].append((owner,data))
        else:self.items[key].append((owner,data))
        if key in self.busy or key in self.running or key in self.blocked:await self.announce(key)
        self.kick(key)
    async def announce(self,key):
        for index,(owner,data) in enumerate(self.items.get(key,()),1):
            await self.notify(owner,{'type':'queue_update','source_app':key[0],'session_id':key[1],'request_id':data.get('request_id',''),'position':index})
    def kick(self,key,force=False):
        if key in self.busy or key in self.blocked or (key in self.running and not force) or not self.items.get(key):return
        self.busy.add(key);task=asyncio.create_task(self._run(key));self.tasks.add(task);task.add_done_callback(self.tasks.discard)
    async def _run(self,key):
        try:
            while self.items.get(key) and key not in self.running and key not in self.blocked:
                owner,data=self.items[key].popleft();await self.announce(key)
                try:
                    await self.dispatch(owner,data)
                except Exception:await self.notify(owner,{'type':'queue_error','source_app':key[0],'session_id':key[1],'request_id':data.get('request_id','')})
        finally:
            self.busy.discard(key)
            if not self.items.get(key):self.items.pop(key,None)
    async def cancel(self,key,owner,request_id):
        entries=self.items.get(key,deque());kept=deque();removed=False
        for ws,data in entries:
            if ws is owner and data.get('request_id')==request_id:removed=True
            else:kept.append((ws,data))
        self.items[key]=kept;await self.announce(key);return removed
    async def observe(self,data):
        key=(data.get('source_app'),data.get('session_id'));kind=data.get('type')
        if kind=='status_update' and data.get('status')=='running':self.running.add(key)
        elif (kind=='status_update' and data.get('status')=='idle') or kind=='message_received':self.running.discard(key);self.kick(key)
    async def disconnect(self,owner):
        for key,ws in list(self.blocked_owners.items()):
            if ws is owner:self.blocked.discard(key);self.blocked_owners.pop(key,None);self.kick(key)
        for key in list(self.items):
            self.items[key]=deque((ws,d) for ws,d in self.items[key] if ws is not owner);await self.announce(key)
