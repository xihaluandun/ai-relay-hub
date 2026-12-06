import json, secrets
from pathlib import Path
class Secrets:
    def __init__(self, root):
        self.path = Path(root) / 'data' / 'bridge_credentials.json'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try: self.values = json.loads(self.path.read_text(encoding='utf-8'))
        except (FileNotFoundError, ValueError): self.values = {}
        for key in ('extension', 'hook'):
            if key not in self.values: self.values[key] = secrets.token_urlsafe(32)
        self.save()
    def save(self): self.path.write_text(json.dumps(self.values), encoding='utf-8')
    def reset(self, key):
        self.values[key] = secrets.token_urlsafe(32); self.save(); return self.values[key]
    def valid(self, key, value): return isinstance(value,str) and secrets.compare_digest(self.values[key],value)
