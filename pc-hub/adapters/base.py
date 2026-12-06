from abc import ABC, abstractmethod
class Adapter(ABC):
    @abstractmethod
    async def reply(self, text, attachments): ...
