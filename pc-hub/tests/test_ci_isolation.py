from core import network


def test_disabled_mdns_does_not_enumerate_network(monkeypatch):
    def fail_if_called():
        raise AssertionError('network enumeration should not run')

    monkeypatch.setattr(network, 'addresses', fail_if_called)
    assert network.advertise({'mdns': False}) is None


def test_mdns_failure_closes_partially_created_instance(monkeypatch):
    calls = []

    class FakeZeroconf:
        def __init__(self, interfaces):
            calls.append('created')

        def register_service(self, info):
            raise RuntimeError('fixture')

        def close(self):
            calls.append('closed')

    monkeypatch.setattr(network, 'addresses', lambda: [{'kind': 'lan', 'address': '127.0.0.1', 'interface': 'fixture'}])
    monkeypatch.setattr(network, 'Zeroconf', FakeZeroconf)
    assert network.advertise({'mdns': True}) is None
    assert calls == ['created', 'closed']
