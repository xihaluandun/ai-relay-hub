"""Local desktop helpers; no browser profile data is read."""
import os,re,shutil,urllib.request,json
from pathlib import Path

def browsers():
    env=[os.environ.get('PROGRAMFILES',''),os.environ.get('PROGRAMFILES(X86)',''),os.environ.get('LOCALAPPDATA','')]
    candidates={'Chrome':('Google/Chrome/Application/chrome.exe','chrome.exe'),'Edge':('Microsoft/Edge/Application/msedge.exe','msedge.exe'),'Brave':('BraveSoftware/Brave-Browser/Application/brave.exe','brave.exe')}
    return [{'name':name,'installed':bool(shutil.which(binary) or any((Path(base)/relative).is_file() for base in env if base))} for name,(relative,binary) in candidates.items()]

def check_update(repo,opener=urllib.request.urlopen):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',str(repo)) or repo.startswith('owner/'):
        return {'ok':False,'message':'请先在配置中设置 GitHub 仓库'}
    try:
        request=urllib.request.Request('https://api.github.com/repos/'+repo+'/releases/latest',headers={'Accept':'application/vnd.github+json','User-Agent':'AI-Relay-Hub'})
        with opener(request,timeout=5) as response:data=json.load(response)
        from urllib.parse import urlsplit
        link=data.get('html_url','');u=urlsplit(link)
        if u.scheme!='https' or u.hostname!='github.com' or not u.path.startswith('/'+repo+'/releases/'):raise ValueError('invalid link')
        version=str(data.get('tag_name',''))[:100];match=re.fullmatch(r'v?(\d+)\.(\d+)(?:\.(\d+))?',version);newer=tuple(int(x or 0) for x in match.groups())>(0,1,0) if match else None
        return {'ok':True,'version':version,'newer':newer,'summary':str(data.get('body',''))[:1000],'url':link}
    except (OSError,ValueError,TypeError,KeyError):return {'ok':False,'message':'暂时无法检查更新'}
