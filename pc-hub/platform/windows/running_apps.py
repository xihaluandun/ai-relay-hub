from core.config import EXE_PATTERN, PRESETS

SYSTEM_PROCESSES={
    'explorer.exe','textinputhost.exe','applicationframehost.exe',
    'shellexperiencehost.exe','startmenuexperiencehost.exe','searchhost.exe',
    'searchapp.exe','lockapp.exe','sihost.exe','dwm.exe','systemsettings.exe',
    'windowsinternal.composableshell.experiences.textinput.inputapp.exe',
}

def scan_running_apps():
    # Enumerate visible top-level windows only. Never read or return captions or paths.
    import psutil, win32gui, win32process
    found={}
    def collect(handle, _):
        try:
            if not win32gui.IsWindowVisible(handle): return True
            pid=win32process.GetWindowThreadProcessId(handle)[1]
            process=psutil.Process(pid).name()
            if not isinstance(process,str) or not EXE_PATTERN.fullmatch(process): return True
            folded=process.casefold()
            if folded in SYSTEM_PROCESSES or folded in found: return True
            preset=next((item for item in PRESETS if item['process_name'].casefold()==folded),None)
            label=preset['label'] if preset else process[:-4]
            found[folded]={'label':label,'process_name':process}
        except Exception: pass
        return True
    win32gui.EnumWindows(collect,None)
    return sorted(found.values(),key=lambda x:(x['label'].casefold(),x['process_name'].casefold()))
