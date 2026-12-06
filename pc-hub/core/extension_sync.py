"""Mirror the packaged extension into a stable, ignored local folder."""
import os,sys
from pathlib import Path

def sync_extension(root):
    root=Path(root);source=Path(getattr(sys,'_MEIPASS',str(root)))/'browser-extension';target=root/'data'/'browser-extension'
    if not source.is_dir():raise FileNotFoundError('extension source missing')
    target.mkdir(parents=True,exist_ok=True);base=target.resolve()
    files=sorted((p for p in source.rglob('*') if p.is_file() and not p.is_symlink()),key=lambda p:p.name=='manifest.json')
    for item in files:
        rel=item.relative_to(source)
        if any(part.startswith('.') for part in rel.parts) or item.stat().st_size>4*1024*1024:continue
        output=target/rel;output.parent.mkdir(parents=True,exist_ok=True)
        if output.is_symlink() or not output.resolve().is_relative_to(base):raise ValueError('invalid extension target')
        content=item.read_bytes()
        if output.exists() and output.read_bytes()==content:continue
        temporary=output.with_name(output.name+'.tmp')
        if temporary.is_symlink():raise ValueError('invalid temporary target')
        try:temporary.write_bytes(content);os.replace(temporary,output)
        finally:temporary.unlink(missing_ok=True)
    return target
