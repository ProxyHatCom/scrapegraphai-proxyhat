"""The browser gets a local forwarder that adds the gateway login (microsoft/playwright#40194)."""

import base64
import socket
import threading
from urllib.parse import urlparse

import pytest
from proxyhat import forwarder

from scrapegraphai_proxyhat import proxy as proxy_mod
from scrapegraphai_proxyhat import proxyhat_graph_config, proxyhat_proxy, release_proxy


@pytest.fixture(autouse=True)
def _forwarder_on(monkeypatch):
    monkeypatch.delenv("PROXYHAT_LOCAL_FORWARDER", raising=False)
    yield
    with forwarder._shared_lock:
        leftovers = [fwd for fwd, _ in forwarder._shared.values()]
        forwarder._shared.clear()
    for fwd in leftovers:
        fwd.close()


def _is_listening(server: str) -> bool:
    port = int(server.rsplit(":", 1)[1])
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
    except OSError:
        return False
    return True


def _refs_of(server: str) -> int:
    return next(refs for fwd, refs in forwarder._shared.values() if fwd.server == "http://" + server)


class _FakeGateway:
    """Accepts one CONNECT, records it, answers 200 and echoes the tunnel."""

    def __init__(self):
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.request = b""
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        conn, _ = self.sock.accept()
        with conn:
            while b"\r\n\r\n" not in self.request:
                self.request += conn.recv(4096)
            conn.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            conn.sendall(conn.recv(4096))


def test_proxy_points_at_a_local_forwarder_without_a_password():
    proxy = proxyhat_proxy(username="ph-1", password="secret", country="us")
    assert set(proxy) == {"server"}
    assert proxy["server"].startswith("127.0.0.1:")
    assert _is_listening(proxy["server"])


def test_server_passes_scrapegraphai_proxy_parsing():
    # parse_or_search_proxy needs an IPv4 or dotted host, and the search nodes build
    # f"http://{server}": no scheme in the server keeps that URL valid.
    server = proxyhat_proxy(username="ph-1", password="secret")["server"]
    parsed = urlparse(f"http://{server}")
    assert parsed.hostname == "127.0.0.1"
    assert parsed.port and parsed.port > 0


def test_sticky_login_reaches_the_gateway(monkeypatch):
    gate = _FakeGateway()
    monkeypatch.setattr(proxy_mod, "PROXYHAT_GATEWAY", "127.0.0.1")
    monkeypatch.setattr(proxy_mod, "PROXYHAT_PORT_HTTP", gate.port)
    server = proxyhat_proxy(username="ph-1", password="secret", country="de")["server"]

    port = int(server.rsplit(":", 1)[1])
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(b"CONNECT example.com:443 HTTP/1.1\r\nHost: example.com:443\r\n\r\n")
        head = b""
        while b"\r\n\r\n" not in head:
            head += conn.recv(4096)
        assert head.startswith(b"HTTP/1.1 200")
        conn.sendall(b"ping")
        assert conn.recv(4) == b"ping"

    auth = next(line for line in gate.request.split(b"\r\n") if line.lower().startswith(b"proxy-authorization:"))
    user, _, password = base64.b64decode(auth.split()[-1]).decode().partition(":")
    assert user.startswith("ph-1-country-de-sid-") and user.endswith("-ttl-30m")
    assert password == "secret"


def test_graph_config_carries_the_local_proxy():
    config = proxyhat_graph_config({"llm": {"model": "x"}}, username="ph-1", password="secret")
    assert set(config["loader_kwargs"]["proxy"]) == {"server"}
    assert config["loader_kwargs"]["proxy"]["server"].startswith("127.0.0.1:")
    assert config["llm"] == {"model": "x"}


def test_release_stops_the_forwarder_of_a_dict_or_a_graph_config():
    proxy = proxyhat_proxy(username="ph-1", password="secret")
    server = proxy["server"]
    release_proxy(proxy)
    assert not _is_listening(server)
    assert "server" not in proxy
    release_proxy(proxy)  # a second release is ignored

    config = proxyhat_graph_config({}, username="ph-1", password="secret")
    server = config["loader_kwargs"]["proxy"]["server"]
    release_proxy(config)
    assert not _is_listening(server)


def test_rotating_proxies_share_one_forwarder_until_both_are_released():
    first = proxyhat_proxy(username="ph-1", password="secret", sticky=False)
    second = proxyhat_proxy(username="ph-1", password="secret", sticky=False)
    assert first == second
    assert _refs_of(first["server"]) == 2
    server = second["server"]
    release_proxy(first)
    release_proxy(first)  # a second release of one dict keeps the other's reference
    assert _refs_of(server) == 1
    assert _is_listening(server)
    release_proxy(second)
    assert not _is_listening(server)


def test_each_sticky_proxy_gets_its_own_forwarder():
    first = proxyhat_proxy(username="ph-1", password="secret")
    second = proxyhat_proxy(username="ph-1", password="secret")
    assert first != second  # one sid each, so one exit IP each


def test_release_ignores_gateway_dicts_and_configs_without_a_proxy(monkeypatch):
    monkeypatch.setenv("PROXYHAT_LOCAL_FORWARDER", "0")
    gateway = proxyhat_proxy(username="ph-1", password="secret")
    assert gateway["server"] == "http://gate.proxyhat.com:8080"
    release_proxy(gateway)
    release_proxy({"llm": {}})
    release_proxy({"loader_kwargs": {}})


@pytest.mark.parametrize("value", ["0", "false", "off"])
def test_opt_out_returns_the_gateway_and_login(monkeypatch, value):
    monkeypatch.setenv("PROXYHAT_LOCAL_FORWARDER", value)
    proxy = proxyhat_proxy(username="ph-1", password="secret", protocol="socks5")
    assert proxy["server"] == "socks5://gate.proxyhat.com:1080"
    assert proxy["password"] == "secret"
