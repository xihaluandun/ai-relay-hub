import importlib, sys, types
from pathlib import Path

def load_windows(config):
    root=Path(__file__).resolve().parents[1]/'platform'
    if 'hub_platform' not in sys.modules:
        module=types.ModuleType('hub_platform');module.__path__=[str(root)];module.__package__='hub_platform'
        sys.modules['hub_platform']=module
    return importlib.import_module('hub_platform.windows').WindowsPlatform(config)
