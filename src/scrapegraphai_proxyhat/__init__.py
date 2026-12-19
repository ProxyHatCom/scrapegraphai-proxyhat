"""scrapegraphai-proxyhat — route ScrapeGraphAI graphs through ProxyHat residential proxies."""

from scrapegraphai_proxyhat._resolve import ProxyHatConfigError, resolve_credentials
from scrapegraphai_proxyhat.proxy import (
    proxyhat_graph_config,
    proxyhat_proxy,
    proxyhat_proxy_url,
    release_proxy,
)

__all__ = [
    "ProxyHatConfigError",
    "proxyhat_graph_config",
    "proxyhat_proxy",
    "proxyhat_proxy_url",
    "release_proxy",
    "resolve_credentials",
]
__version__ = "0.3.0"
