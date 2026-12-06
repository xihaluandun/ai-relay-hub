import httpx
from .base import Adapter
class OllamaAdapter(Adapter):
    def __init__(self, config): self.config = config
    async def reply(self, text, attachments):
        try:
            async with httpx.AsyncClient(timeout=90) as client:
                r = await client.post(self.config.get('ollama_url', 'http://127.0.0.1:11434') + '/api/generate', json={'model': self.config.get('ollama_model', 'llama3.2'), 'prompt': text, 'stream': False}); r.raise_for_status(); return r.json()['response']
        except Exception: return '本地 Ollama 暂不可用，请检查服务与模型。'
