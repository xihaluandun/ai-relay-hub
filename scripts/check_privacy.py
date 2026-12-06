import ipaddress, re, subprocess, sys
from pathlib import Path
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
root = Path(__file__).resolve().parents[1]
result = subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'], cwd=root, capture_output=True, check=True)
paths = set(result.stdout.decode('utf-8').split('\0')) - {''}
patterns = [re.compile(r'(?i)[a-z]:[\\/]users[\\/]'), re.compile(r'(?i)[a-z]:[\\/]projects[\\/]'), re.compile(r'(?i)(?:sk' + r'-|AI' + r'za|gh' + r'p_|xox' + r'b-)[A-Za-z0-9_-]{12,}')]
ip = re.compile(r'(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])')
issues = []
for name in sorted(paths):
    path=root/name
    if not path.is_file(): continue
    if path.parent == root/'docs'/'screenshots' and path.suffix.lower() == '.png':
        try:
            from PIL import Image
            with Image.open(path) as image:
                if image.format != 'PNG' or image.info:
                    raise ValueError('unexpected image metadata')
                image.verify()
        except (OSError, ValueError, SyntaxError, RuntimeError):
            issues.append((name, '截图格式无效或包含元数据'))
        continue
    try: content=path.read_text(encoding='utf-8-sig')
    except (UnicodeError, OSError):
        issues.append((name, '无法扫描的非文本文件')); continue
    for n,line in enumerate(content.splitlines(),1):
        found=any(p.search(line) for p in patterns)
        for match in ip.findall(line):
            try:
                address=ipaddress.ip_address(match)
                if (address.is_private and not address.is_loopback and not address.is_unspecified) or address in ipaddress.ip_network((1681915904, 10)): found=True
            except ValueError: pass
        if found: issues.append((name, '第 %s 行' % n))
for name, reason in issues: print('隐私告警:', name, reason)
print('隐私告警数量:', len(issues))
sys.exit(bool(issues))
