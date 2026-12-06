import fnmatch, io, os, time, uuid, re
from pathlib import Path
from PIL import Image
BLOCKED = ['.ssh', '.gnupg', '.aws', '.kube', '.codex', '.gemini', 'appdata', 'ntuser.dat', 'cookies', 'login data', '*.pem', '*.key', '*.pfx', '*.env', '.env', 'id_rsa*']
IMAGES = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}
class Files:
    def __init__(self, root, config):
        self.root = Path(root); self.config = config; self.uploads = self.root / 'uploads'; self.uploads.mkdir(exist_ok=True)
    def safe(self, value):
        p = Path(value)
        if not p.is_absolute() or '..' in p.parts: raise ValueError('invalid path')
        resolved = p.resolve()
        patterns = BLOCKED + self.config.get('blocked_patterns', [])
        for part in list(p.parts) + list(resolved.parts):
            if any(fnmatch.fnmatchcase(part.lower(), pat.lower()) for pat in patterns): raise ValueError('blocked path')
        roots = [Path(x).resolve() for x in self.config.get('allowed_roots', [])]
        if roots and not any(resolved == root or root in resolved.parents for root in roots): raise ValueError('outside allowed roots')
        return resolved
    def roots(self):
        home = Path.home(); candidates = [(x, home / y) for x,y in [('桌面','Desktop'),('文档','Documents'),('下载','Downloads')]]
        if os.name == 'nt':
            import string
            candidates += [(c + ':', Path(c + ':/')) for c in string.ascii_uppercase if Path(c + ':/').exists()]
        else: candidates += [('/', Path('/'))]
        out = []
        for name, p in candidates:
            try:
                p = self.safe(p)
                if p.exists(): out.append({'name': name, 'path': str(p)})
            except (ValueError, OSError): pass
        for root in self.config.get('allowed_roots', []):
            try:
                p = self.safe(root)
                if p.exists() and not any(x['path'] == str(p) for x in out): out.append({'name': p.name or str(p), 'path': str(p)})
            except (ValueError, OSError): pass
        return out
    def list(self, path, q=''):
        p = self.safe(path); result = []
        for item in p.iterdir():
            if q.casefold() not in item.name.casefold(): continue
            try:
                target = self.safe(item); st = target.stat(); directory = target.is_dir()
                result.append({'name': item.name, 'path': str(target), 'is_dir': directory, 'size': st.st_size, 'mtime': st.st_mtime, 'is_image': not directory and target.suffix.lower() in IMAGES})
            except (ValueError, OSError): continue
        return sorted(result, key=lambda x: (not x['is_dir'], x['name'].casefold()))
    def thumbnail(self, path):
        p = self.safe(path)
        if p.suffix.lower() not in IMAGES: raise ValueError('not an image')
        with Image.open(p) as im:
            im.thumbnail((240, 240)); im = im.convert('RGB'); out = io.BytesIO(); im.save(out, format='JPEG'); return out.getvalue()
    def clean(self):
        cutoff = time.time() - float(self.config.get('upload_max_age_hours', 24)) * 3600
        for p in self.uploads.iterdir():
            if p.is_file() and p.stat().st_mtime < cutoff: p.unlink()
    def upload(self, file, original_name=''):
        suffix = Path(original_name.replace('\\', '/').split('/')[-1]).suffix.lower()
        if not re.fullmatch(r'\.[a-z0-9]{1,12}', suffix): suffix = ''
        file_id = uuid.uuid4().hex + suffix
        path = self.uploads / file_id
        limit = int(float(self.config.get('max_upload_mb', 50)) * 1024 * 1024)
        size = 0
        try:
            with path.open('xb') as out:
                while chunk := file.read(1024 * 1024):
                    size += len(chunk)
                    if size > limit: raise OverflowError('upload too large')
                    out.write(chunk)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {'file_id': file_id, 'filename': file_id, 'size': size}
    def uploaded(self, file_id):
        if not re.fullmatch(r'[0-9a-f]{32}(?:\.[a-z0-9]{1,12})?', str(file_id)): raise ValueError('invalid upload')
        p = self.uploads / file_id
        if p.is_symlink() or not p.is_file() or p.resolve().parent != self.uploads.resolve(): raise ValueError('missing upload')
        return p
