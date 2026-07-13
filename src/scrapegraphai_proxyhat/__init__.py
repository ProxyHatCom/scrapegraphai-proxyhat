"""scrapegraphai-proxyhat — route ScrapeGraphAI graphs through ProxyHat residential proxies."""

from scrapegraphai_proxyhat._resolve import ProxyHatConfigError, resolve_credentials
from scrapegraphai_proxyhat.proxy import (
    proxyhat_graph_config,
    proxyhat_proxy,
    proxyhat_proxy_url,
)

__all__ = [
    "ProxyHatConfigError",
    "proxyhat_graph_config",
    "proxyhat_proxy",
    "proxyhat_proxy_url",
    "resolve_credentials",
]
__version__ = "0.1.0"
