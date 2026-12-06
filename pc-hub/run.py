import uvicorn
from core.config import load
if __name__ == '__main__':
    config=load()
    uvicorn.run('main:app',host=config.get('host','0.0.0.0'),port=int(config.get('port',8765)),access_log=False)
