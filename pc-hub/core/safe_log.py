import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from core.config import ROOT

def log(stage,error=None):
    try:
        logger=logging.getLogger('relay.safe')
        if not logger.handlers:
            folder=ROOT/'logs';folder.mkdir(parents=True,exist_ok=True)
            handler=RotatingFileHandler(folder/'hub.log',maxBytes=262144,backupCount=3,encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'));logger.addHandler(handler);logger.setLevel(logging.INFO);logger.propagate=False
        kind=type(error).__name__ if error is not None else 'status'
        logger.info('%s %s',stage,kind)
    except Exception:pass
