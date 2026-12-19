"""Build a ScrapeGraphAI proxy from ProxyHat residential gateway credentials.

ScrapeGraphAI configures a scraping pipeline via a ``graph_config`` dict and
routes every fetch through a proxy set at ``graph_config["loader_kwargs"]["proxy"]``.
That proxy is a Playwright-style ``ProxySettings`` mapping — ``server`` /
``username`` / ``password`` — which ScrapeGraphAI hands to its ``ChromiumLoader``
(and on to Playwright) via ``parse_or_search_proxy``.

``proxyhat_proxy`` returns that mapping; ``proxyhat_graph_config`` merges it into
``loader_kwargs.proxy`` over your existing config (llm etc. preserved);
``proxyhat_proxy_url`` returns the raw ``http://…@gate.proxyhat.com:8080`` URL.

The browser does not get the gateway login: with a password in the proxy settings,
Chromium's request restart on Google and YouTube (an HTTP/2 ``ACCEPT_CH`` frame)
hangs until the timeout (microsoft/playwright#40194). ``proxyhat_proxy`` instead
points at a local forwarder on ``127.0.0.1`` that adds the login on the way to the
gateway. ``PROXYHAT_LOCAL_FORWARDER=0`` restores the gateway and login in the dict.
"""

from __future__ import annotations

from typing import Any

from proxyhat import (
    PROXYHAT_GATEWAY,
    PROXYHAT_PORT_HTTP,
    PROXYHAT_PORT_SOCKS5,
    build_connection_url,
    build_proxy_username,
)
from proxyhat.forwarder import acquire_local_proxy, local_forwarder_enabled, release_local_proxy

from scrapegraphai_proxyhat._resolve import require_region_for_city, resolve_credentials

# Sensible default for a scraping run: pin one residential IP for the whole
# session so a multi-page scrape (pagination, JS clicks, retries) looks like a
# single consistent visitor. Pass sticky=False for a fresh IP per connection.
DEFAULT_STICKY = "30m"


def proxyhat_proxy(
    *,
    api_key: str | None = None,
    username: str | None = None,
    password: str | None = None,
    sub_user: str | None = None,
    country: str | None = None,
    region: str | None = None,
    city: str | None = None,
    sticky: bool | str | None = DEFAULT_STICKY,
    filter: str | None = None,
    protocol: str = "http",
) -> dict[str, str]:
    """Return a ScrapeGraphAI / Playwright proxy dict for the ProxyHat gateway.

    The returned mapping is ``{"server": "127.0.0.1:<port>"}``: a local forwarder,
    started on first use, that adds the gateway login (the SDK-built targeting
    grammar and the sub-user password) on the way to ``gate.proxyhat.com``. The
    server has no scheme, which Playwright reads as an HTTP proxy and which
    ScrapeGraphAI's search nodes turn into a working ``http://`` URL. Put it at
    ``graph_config["loader_kwargs"]["proxy"]`` (or let :func:`proxyhat_graph_config`
    do it for you), and pass it to :func:`release_proxy` when you are done with a
    sticky one; the forwarder otherwise runs until the process exits.

    With ``PROXYHAT_LOCAL_FORWARDER=0`` the mapping is the 0.2 one,
    ``{"server", "username", "password"}`` with ``server`` the gateway
    (``http://gate.proxyhat.com:8080`` or ``socks5://…:1080``), for a browser that
    cannot reach this machine's ``127.0.0.1``.

    Sticky vs rotating:

    - ``sticky="30m"`` (default) or ``sticky=True`` pins one residential IP for
      the whole scrape — recommended so pagination/JS stay on one identity.
    - ``sticky=False`` (or ``None``) rotates: a fresh residential IP per connection.
    - ``sticky="2h"`` sets a custom session lifetime.

    Geo/quality targeting: ``country`` (ISO code or ``"any"``), ``region``,
    ``city``, ``filter`` (AI IP-quality tier).
    """
    user, pw = resolve_credentials(
        api_key=api_key,
        username=username,
        password=password,
        sub_user=sub_user,
    )
    require_region_for_city(region, city)
    gateway_username = build_proxy_username(
        user,
        country=country,
        region=region,
        city=city,
        sticky=sticky,
        filter=filter,
    )
    port = PROXYHAT_PORT_SOCKS5 if protocol == "socks5" else PROXYHAT_PORT_HTTP
    server = f"{protocol}://{PROXYHAT_GATEWAY}:{port}"
    if local_forwarder_enabled():
        local = acquire_local_proxy(server, gateway_username, pw)
        return {"server": local.removeprefix("http://")}
    return {"server": server, "username": gateway_username, "password": pw}


def release_proxy(proxy: dict[str, Any]) -> None:
    """Stop the local forwarder behind a :func:`proxyhat_proxy` dict or a graph config.

    Takes what :func:`proxyhat_proxy` or :func:`proxyhat_graph_config` returned.
    Each call to those started (or shared) one forwarder; release it once the graph
    has run. The release takes ``server`` out of the dict, so the dict no longer
    points at the forwarder: a second release of it is ignored and cannot drop the
    reference another graph holds on a shared forwarder. A gateway dict
    (``PROXYHAT_LOCAL_FORWARDER=0``) or a config without a proxy is ignored.
    """
    loader_kwargs = proxy.get("loader_kwargs")
    if isinstance(loader_kwargs, dict):
        proxy = loader_kwargs.get("proxy") or {}
    server = proxy.get("server") if isinstance(proxy, dict) else None
    if not isinstance(server, str) or not server.removeprefix("http://").startswith("127.0.0.1:"):
        return
    del proxy["server"]
    release_local_proxy("http://" + server.removeprefix("http://"))


def proxyhat_proxy_url(
    *,
    api_key: str | None = None,
    username: str | None = None,
    password: str | None = None,
    sub_user: str | None = None,
    country: str | None = None,
    region: str | None = None,
    city: str | None = None,
    sticky: bool | str | None = DEFAULT_STICKY,
    filter: str | None = None,
    protocol: str = "http",
) -> str:
    """Return the raw ProxyHat connection URL (credentials embedded).

    Example: ``http://<user>-country-us-sid-<id>-ttl-30m:<pass>@gate.proxyhat.com:8080``.
    Handy for HTTP clients that want a single proxy URL string. Do not hand it to
    a Chromium browser: with the login in the proxy, Google and YouTube hang
    there; use :func:`proxyhat_proxy` for browsers.
    """
    user, pw = resolve_credentials(
        api_key=api_key,
        username=username,
        password=password,
        sub_user=sub_user,
    )
    require_region_for_city(region, city)
    return build_connection_url(
        username=user,
        password=pw,
        country=country,
        region=region,
        city=city,
        sticky=sticky,
        filter=filter,
        protocol=protocol,
    )


def proxyhat_graph_config(
    base_config: dict[str, Any] | None = None,
    *,
    api_key: str | None = None,
    username: str | None = None,
    password: str | None = None,
    sub_user: str | None = None,
    country: str | None = None,
    region: str | None = None,
    city: str | None = None,
    sticky: bool | str | None = DEFAULT_STICKY,
    filter: str | None = None,
    protocol: str = "http",
) -> dict[str, Any]:
    """Return a ScrapeGraphAI ``graph_config`` with the ProxyHat proxy injected.

    Pass your existing ``graph_config`` as ``base_config`` — your ``llm`` and any
    other keys are preserved; only ``loader_kwargs.proxy`` is set/overwritten.
    Any other ``loader_kwargs`` you already have (``requires_js_support``,
    ``storage_state`` …) are kept. ``base_config`` is not mutated, and a forwarder
    behind a proxy it already had is not released here (another graph may still
    use it): pass ``base_config`` to :func:`release_proxy` yourself if it is done.

    ```python
    from scrapegraphai.graphs import SmartScraperGraph
    from scrapegraphai_proxyhat import proxyhat_graph_config

    graph_config = proxyhat_graph_config(
        {"llm": {"api_key": "sk-...", "model": "openai/gpt-4o-mini"}},
        country="us",           # sticky US residential IP for the whole scrape
    )
    SmartScraperGraph(prompt="...", source="https://example.com", config=graph_config).run()
    ```
    """
    proxy = proxyhat_proxy(
        api_key=api_key,
        username=username,
        password=password,
        sub_user=sub_user,
        country=country,
        region=region,
        city=city,
        sticky=sticky,
        filter=filter,
        protocol=protocol,
    )
    config: dict[str, Any] = dict(base_config or {})
    loader_kwargs = dict(config.get("loader_kwargs") or {})
    loader_kwargs["proxy"] = proxy
    config["loader_kwargs"] = loader_kwargs
    return config
