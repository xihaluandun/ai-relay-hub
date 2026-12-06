"""Cloudflare Tunnel process manager. Credentials stay in a local ignored file."""
import json, os, re, shutil, subprocess, threading, hashlib, platform, urllib.request
from urllib.parse import urlsplit
from pathlib import Path

OFFICIAL_DOWNLOAD='https://github.com/cloudflare/cloudflared/releases/latest'
URL=re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com\b',re.I)
def release_asset(name):
    """Read GitHub release metadata; use its official release page if API access is restricted."""
    if name not in ('cloudflared-windows-amd64.exe','cloudflared-windows-arm64.exe'):raise ValueError('unsupported asset')
    headers={'Accept':'application/vnd.github+json','User-Agent':'AI-Relay-Hub'}
    try:
        request=urllib.request.Request('https://api.github.com/repos/cloudflare/cloudflared/releases/latest',headers=headers)
        with urllib.request.urlopen(request,timeout=20) as response:
            if urlsplit(response.geturl()).hostname!='api.github.com':raise ValueError('unexpected release source')
            release=json.load(response)
        asset=next(x for x in release.get('assets',[]) if x.get('name')==name)
        digest=str(asset.get('digest') or '');size=int(asset.get('size') or 0);link=str(asset.get('browser_download_url') or '')
        if not re.fullmatch(r'sha256:[0-9a-f]{64}',digest) or not 0<size<=200*1024*1024:raise ValueError('release checksum unavailable')
        return link,digest,size
    except Exception:
        request=urllib.request.Request('https://github.com/cloudflare/cloudflared/releases/latest',headers={'User-Agent':'AI-Relay-Hub'})
        with urllib.request.urlopen(request,timeout=20) as response:
            u=urlsplit(response.geturl());tag=re.fullmatch(r'/cloudflare/cloudflared/releases/tag/([A-Za-z0-9._-]+)',u.path)
            if u.scheme!='https' or u.hostname!='github.com' or not tag:raise ValueError('unexpected release page')
        path='/cloudflare/cloudflared/releases/expanded_assets/'+tag.group(1)
        with urllib.request.urlopen(urllib.request.Request('https://github.com'+path,headers={'User-Agent':'AI-Relay-Hub'}),timeout=20) as response:
            u=urlsplit(response.geturl())
            if u.scheme!='https' or u.hostname!='github.com' or u.path!=path:raise ValueError('unexpected asset page')
            html=response.read(5*1024*1024+1)
            if len(html)>5*1024*1024:raise ValueError('asset page too large')
        html=html.decode('utf-8');asset_path='/cloudflare/cloudflared/releases/download/'+tag.group(1)+'/'+name
        match=re.search('href="'+re.escape(asset_path)+'"',html)
        if not match:raise ValueError('asset not found')
        end=html.find('</li>',match.end());section=html[match.end():end if end!=-1 else match.end()+5000]
        digest=re.search(r'sha256:[0-9a-f]{64}',section)
        if not digest:raise ValueError('release checksum unavailable')
        return 'https://github.com'+asset_path,digest.group(0),0

class Tunnel:
    def __init__(self,root,port):
        self.root=Path(root);self.port=int(port);self.proc=None;self.url=None;self.error=None;self.phase='idle';self.progress=None;self._lock=threading.RLock();self._generation=0;self._worker=None
    def executable(self):
        name='cloudflared.exe' if os.name=='nt' else 'cloudflared';local=self.root/name;managed=self.root/'data'/'bin'/name
        return str(managed) if managed.is_file() else str(local) if local.is_file() else shutil.which(name)
    def token_path(self):return self.root/'data'/'tunnel.json'
    def save_token(self,token,public_url=""):
        if not isinstance(token,str) or len(token)>8192 or '\n' in token or '\r' in token:raise ValueError('配置无效')
        from urllib.parse import urlsplit
        public_url=str(public_url or '').rstrip('/')
        if public_url:
            u=urlsplit(public_url)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.path not in ('','/') or u.query or u.fragment or u.hostname.lower()=='localhost':raise ValueError('地址无效')
        path=self.token_path();path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps({'token':token,'public_url':public_url}),encoding='utf-8')
    def has_token(self):
        try:return bool(json.loads(self.token_path().read_text(encoding='utf-8')).get('token'))
        except (OSError,ValueError):return False
    def start(self,mode='quick'):
        if self.proc and self.proc.poll() is None:return self.state()
        executable=self.executable()
        if not executable:
            if os.name!='nt':self.error='自动下载仅支持 Windows，请从 Cloudflare 官方渠道获取';return self.state()
            with self._lock:
                if self._worker and self._worker.is_alive():return self.state()
                self._generation+=1;generation=self._generation;self.phase='downloading';self.progress=0;self.error=None
                self._worker=threading.Thread(target=self._prepare,args=(mode,generation),daemon=True);self._worker.start()
            return self.state()
        env=os.environ.copy();args=[executable,'tunnel']
        if mode=='fixed':
            try:
                saved=json.loads(self.token_path().read_text(encoding='utf-8'));token=saved.get('token','');fixed_url=saved.get('public_url','')
            except (OSError,ValueError):token='';fixed_url=''
            if not token:self.error='请先填写固定隧道凭据';return self.state()
            env['TUNNEL_TOKEN']=token;args+=['run']
        elif mode=='quick':args+=['--url','http://127.0.0.1:'+str(self.port)]
        else:raise ValueError('隧道模式无效')
        self.url=fixed_url if mode=='fixed' and fixed_url else None;self.error=None;self.phase='connecting'
        try:self.proc=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except OSError:self.error='隧道启动失败';self.phase='error';return self.state()
        threading.Thread(target=self._read,args=(self.proc,),daemon=True).start();return self.state()
    def _prepare(self,mode,generation):
        target=self.root/'data'/'bin'/'cloudflared.exe';partial=target.with_suffix('.download')
        try:
            arch=platform.machine().lower();asset_name='cloudflared-windows-arm64.exe' if arch in ('arm64','aarch64') else 'cloudflared-windows-amd64.exe'
            link,digest,size=release_asset(asset_name)
            u=urlsplit(link)
            if u.scheme!='https' or u.hostname!='github.com' or not u.path.startswith('/cloudflare/cloudflared/releases/download/'):raise ValueError('unexpected download source')
            target.parent.mkdir(parents=True,exist_ok=True);hashsum=hashlib.sha256();count=0
            with urllib.request.urlopen(urllib.request.Request(link,headers={'User-Agent':'AI-Relay-Hub'}),timeout=30) as response:
                final=urlsplit(response.geturl());host=(final.hostname or '').lower()
                if final.scheme!='https' or not (host=='github.com' or host.endswith('.githubusercontent.com')):raise ValueError('unexpected redirect')
                if not size:
                    size=int(response.headers.get('Content-Length') or 0)
                    if not 0<size<=200*1024*1024:raise ValueError('download size unavailable')
                with partial.open('wb') as output:
                    while True:
                        chunk=response.read(128*1024)
                        if not chunk:break
                        with self._lock:
                            if generation!=self._generation:return
                        count+=len(chunk)
                        if count>size:raise ValueError('unexpected download size')
                        output.write(chunk);hashsum.update(chunk)
                        with self._lock:self.progress=min(99,int(count*100/size))
            if count!=size or hashsum.hexdigest()!=digest[7:]:raise ValueError('checksum mismatch')
            with partial.open('rb') as stream:
                if stream.read(2)!=b'MZ':raise ValueError('invalid executable')
            with self._lock:
                if generation!=self._generation:return
                os.replace(partial,target);self.progress=100;self.phase='connecting';self._worker=None
                self.start(mode)
        except Exception:
            with self._lock:
                if generation==self._generation:self.phase='error';self.error='自动下载失败，请使用 Cloudflare 官方下载链接';self.progress=None
        finally:
            try:partial.unlink(missing_ok=True)
            except OSError:pass
    def _read(self,proc):
        try:
            for line in proc.stdout:
                match=URL.search(line)
                if match and proc is self.proc:self.url=match.group(0);self.phase='running'
        except (OSError,ValueError):pass
    def stop(self):
        with self._lock:self._generation+=1;self.phase='idle';self.progress=None;self.error=None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:self.proc.kill()
        self.proc=None;self.url=None;return self.state()
    def state(self):
        available=bool(self.executable());running=bool(self.proc and self.proc.poll() is None)
        if self.proc and not running and self.phase in ('connecting','running'):
            self.phase='error';self.error='隧道进程已退出，请检查网络或固定隧道配置'
        return {'running':running,'url':self.url,'error':self.error or ('未开启 · 未检测到 cloudflared' if not available and not running and self.phase=='idle' else None),'available':available,'has_token':self.has_token(),'phase':self.phase,'download_percent':self.progress,'download_url':OFFICIAL_DOWNLOAD}
