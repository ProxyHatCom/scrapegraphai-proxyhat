from types import SimpleNamespace

import pytest

from scrapegraphai_proxyhat import (
    ProxyHatConfigError,
    proxyhat_proxy,
    proxyhat_proxy_url,
    resolve_credentials,
)


def sub_user(**kw):
    base = dict(
        uuid="u",
        name=None,
        proxy_username="ph-1",
        proxy_password="pw",
        traffic_limit=0,
        used_traffic=0,
        suspended_at=None,
    )
    base.update(kw)
    return SimpleNamespace(**base)


class TestProxyDict:
    def test_server_user_pass_shape(self):
        # ScrapeGraphAI expects a Playwright-style {server, username, password} dict.
        proxy = proxyhat_proxy(username="ph-1", password="pw", country="us")
        assert proxy["server"] == "http://gate.proxyhat.com:8080"
        assert proxy["username"].startswith("ph-1-country-us")
        assert proxy["password"] == "pw"
        assert set(proxy) == {"server", "username", "password"}

    def test_sticky_default_pins_session(self):
        proxy = proxyhat_proxy(username="ph-1", password="pw")
        # Default is sticky: a session id + 30m TTL is present.
        assert "-sid-" in proxy["username"]
        assert "-ttl-30m" in proxy["username"]

    def test_sticky_false_is_rotating(self):
        proxy = proxyhat_proxy(username="ph-1", password="pw", sticky=False)
        assert "-sid-" not in proxy["username"]
        assert "-ttl-" not in proxy["username"]

    def test_custom_sticky_ttl(self):
        proxy = proxyhat_proxy(username="ph-1", password="pw", sticky="2h")
        assert "-ttl-2h" in proxy["username"]

    def test_geo_targeting(self):
        proxy = proxyhat_proxy(
            username="ph-1",
            password="pw",
            country="de",
            region="berlin",
            city="berlin",
            filter="high",
            sticky=False,
        )
        assert "ph-1-country-de" in proxy["username"]
        assert "-region-berlin" in proxy["username"]
        assert "-city-berlin" in proxy["username"]
        assert "-filter-high" in proxy["username"]

    def test_socks5_protocol(self):
        proxy = proxyhat_proxy(username="ph-1", password="pw", protocol="socks5")
        assert proxy["server"] == "socks5://gate.proxyhat.com:1080"


class TestProxyUrl:
    def test_url_form(self):
        url = proxyhat_proxy_url(username="ph-1", password="pw", country="us", sticky=False)
        assert url == "http://ph-1-country-us:pw@gate.proxyhat.com:8080"

    def test_url_sticky_and_socks5(self):
        url = proxyhat_proxy_url(username="ph-1", password="pw", protocol="socks5")
        assert url.startswith("socks5h://ph-1-country-any")
        assert "-sid-" in url and "-ttl-30m" in url
        assert url.endswith("@gate.proxyhat.com:1080")


class TestCredentialResolution:
    def test_explicit_username_password(self):
        assert resolve_credentials(username="ph-1", password="pw") == ("ph-1", "pw")

    def test_raises_without_credentials(self, monkeypatch):
        for var in ("PROXYHAT_API_KEY", "PROXYHAT_USERNAME", "PROXYHAT_PASSWORD", "PROXYHAT_SUBUSER"):
            monkeypatch.delenv(var, raising=False)
        with pytest.raises(ProxyHatConfigError):
            resolve_credentials()

    def test_api_key_picks_active_sub_user(self, monkeypatch):
        users = [
            sub_user(uuid="s", proxy_username="susp", suspended_at="2026-01-01"),
            sub_user(uuid="g", proxy_username="good", is_traffic_limited=True, traffic_limit=100, used_traffic=100),
            sub_user(uuid="ok", proxy_username="ok", is_traffic_limited=True, traffic_limit=100, used_traffic=1),
        ]
        fake_client = SimpleNamespace(sub_users=SimpleNamespace(list=lambda: users))
        monkeypatch.setattr("scrapegraphai_proxyhat._resolve.ProxyHat", lambda **kw: fake_client)
        assert resolve_credentials(api_key="ph_key") == ("ok", "pw")

    def test_api_key_named_sub_user(self, monkeypatch):
        users = [sub_user(uuid="a", proxy_username="a"), sub_user(uuid="b", name="prod", proxy_username="b")]
        fake_client = SimpleNamespace(sub_users=SimpleNamespace(list=lambda: users))
        monkeypatch.setattr("scrapegraphai_proxyhat._resolve.ProxyHat", lambda **kw: fake_client)
        assert resolve_credentials(api_key="ph_key", sub_user="prod") == ("b", "pw")

    def test_api_key_no_usable_sub_user(self, monkeypatch):
        users = [sub_user(is_traffic_limited=True, traffic_limit=100, used_traffic=100)]
        fake_client = SimpleNamespace(sub_users=SimpleNamespace(list=lambda: users))
        monkeypatch.setattr("scrapegraphai_proxyhat._resolve.ProxyHat", lambda **kw: fake_client)
        with pytest.raises(ProxyHatConfigError):
            resolve_credentials(api_key="ph_key")

    def test_proxy_resolves_via_api_key(self, monkeypatch):
        users = [sub_user(proxy_username="good", proxy_password="secret")]
        fake_client = SimpleNamespace(sub_users=SimpleNamespace(list=lambda: users))
        monkeypatch.setattr("scrapegraphai_proxyhat._resolve.ProxyHat", lambda **kw: fake_client)
        proxy = proxyhat_proxy(api_key="ph_key", country="us", sticky=False)
        assert proxy["username"] == "good-country-us"
        assert proxy["password"] == "secret"
