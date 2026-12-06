"""Keep integration fixtures bounded and independent of the host network."""
from concurrent.futures import TimeoutError
from pathlib import Path
import sys

import pytest
from starlette.testclient import WebSocketTestSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def bounded_websocket_receive(monkeypatch):
    def receive(session):
        future = session.portal.start_task_soon(session._send_rx.receive)
        try:
            return future.result(timeout=10)
        except TimeoutError as exc:
            future.cancel()
            raise AssertionError('WebSocket test receive timed out') from exc

    monkeypatch.setattr(WebSocketTestSession, 'receive', receive)
