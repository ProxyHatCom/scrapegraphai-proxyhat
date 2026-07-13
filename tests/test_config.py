"""Tests for proxyhat_graph_config — the graph_config injector.

ScrapeGraphAI is a heavy optional dependency (LLM + Playwright), so these tests
never import it. They assert the shape we hand ScrapeGraphAI:
``config["loader_kwargs"]["proxy"]`` == a Playwright ``{server, username, password}``
dict, and that merging over a user's base_config preserves everything else.
"""

from scrapegraphai_proxyhat import proxyhat_graph_config


class TestGraphConfig:
    def test_injects_proxy_under_loader_kwargs(self):
        config = proxyhat_graph_config(username="ph-1", password="pw", country="us")
        proxy = config["loader_kwargs"]["proxy"]
        assert proxy["server"] == "http://gate.proxyhat.com:8080"
        assert proxy["username"].startswith("ph-1-country-us")
        assert proxy["password"] == "pw"
        assert set(proxy) == {"server", "username", "password"}

    def test_sticky_by_default(self):
        proxy = proxyhat_graph_config(username="ph-1", password="pw")["loader_kwargs"]["proxy"]
        assert "-sid-" in proxy["username"]
        assert "-ttl-30m" in proxy["username"]

    def test_rotating_option(self):
        proxy = proxyhat_graph_config(username="ph-1", password="pw", sticky=False)["loader_kwargs"]["proxy"]
        assert "-sid-" not in proxy["username"]

    def test_merges_over_base_config_preserving_llm(self):
        base = {
            "llm": {"api_key": "sk-xxx", "model": "openai/gpt-4o-mini"},
            "verbose": True,
            "headless": True,
        }
        config = proxyhat_graph_config(base, username="ph-1", password="pw", country="de")
        # User keys survive untouched.
        assert config["llm"] == {"api_key": "sk-xxx", "model": "openai/gpt-4o-mini"}
        assert config["verbose"] is True
        assert config["headless"] is True
        # Proxy got added.
        assert config["loader_kwargs"]["proxy"]["username"].startswith("ph-1-country-de")

    def test_preserves_existing_loader_kwargs(self):
        base = {"llm": {"model": "x"}, "loader_kwargs": {"requires_js_support": True}}
        config = proxyhat_graph_config(base, username="ph-1", password="pw")
        assert config["loader_kwargs"]["requires_js_support"] is True
        assert "proxy" in config["loader_kwargs"]

    def test_does_not_mutate_base_config(self):
        base = {"llm": {"model": "x"}}
        config = proxyhat_graph_config(base, username="ph-1", password="pw")
        assert "loader_kwargs" not in base
        assert config is not base

    def test_socks5_protocol(self):
        proxy = proxyhat_graph_config(username="ph-1", password="pw", protocol="socks5")["loader_kwargs"]["proxy"]
        assert proxy["server"] == "socks5://gate.proxyhat.com:1080"
