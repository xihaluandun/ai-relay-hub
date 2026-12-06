from .base import Adapter
class MockAdapter(Adapter):
    async def reply(self, text, attachments):
        return '收到：' + text + '\n附件：' + ', '.join(attachments)
