import json, secrets, time, uuid, threading
from pathlib import Path
class Auth:
    def __init__(self, root):
        self._lock=threading.RLock()
        self.path = Path(root) / 'data' / 'devices.json'
        self.devices = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else {}
        self.refresh()
    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.devices), encoding='utf-8')
    def refresh(self):
        with self._lock:
            self.code = f'{secrets.randbelow(1000000):06d}'
            self.expiry = time.monotonic() + 300
            return self.code
    def current(self):
        with self._lock:
            if not self.code or time.monotonic()>=self.expiry:self.refresh()
            return self.code,max(0,int(self.expiry-time.monotonic()))
    def pair(self, code, name):
        with self._lock:
            if not self.code or time.monotonic() >= self.expiry or not secrets.compare_digest(str(code), self.code): return None
            self.code = None
            token, device = secrets.token_urlsafe(32), uuid.uuid4().hex
            self.devices[token] = {'device_id': device, 'device_name': name[:100]}
            self.save()
            return {'token': token, 'device_id': device}
    def valid(self, token): return token in self.devices
    def revoke(self):
        self.devices.clear(); self.save()
