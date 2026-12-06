# PyInstaller specification; build from repository root.
from pathlib import Path
root = Path(SPECPATH).resolve().parents[1]
a = Analysis([str(root/'pc-hub'/'desktop_app.py')], pathex=[str(root/'pc-hub')], datas=[(str(root/'pc-hub'/'web'),'web'),(str(root/'browser-extension'),'browser-extension')], hiddenimports=['main','uvicorn.logging','uvicorn.loops.auto','uvicorn.protocols.http.auto','uvicorn.protocols.websockets.auto','uvicorn.lifespan.on'], hookspath=[], runtime_hooks=[], excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='AI-Relay-Hub', debug=False, bootloader_ignore_signals=False, strip=False, upx=True, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=True, name='AI-Relay-Hub')
