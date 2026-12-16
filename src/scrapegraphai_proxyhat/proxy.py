"""Build a ScrapeGraphAI proxy from ProxyHat residential gateway credentials.

ScrapeGraphAI configures a scraping pipeline via a ``graph_config`` dict and
routes every fetch through a proxy set at ``graph_config["loader_kwargs"]["proxy"]``.
That proxy is a Playwright-style ``ProxySettings`` mapping — ``server`` /
``username`` / ``password`` — which ScrapeGraphAI hands to its ``ChromiumLoader``
(and on to Playwright) via ``parse_or_search_proxy``.

``proxyhat_proxy`` returns exactly that mapping; ``proxyhat_graph_config`` merges
it into ``loader_kwargs.proxy`` over your existing config (llm etc. preserved);
``proxyhat_proxy_url`` returns the raw ``http://…@gate.proxyhat.com:8080`` URL.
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

    The returned mapping is ``{"server", "username", "password"}`` where
    ``server`` is ``http://gate.proxyhat.com:8080`` (or ``socks5://…:1080``),
    ``username`` carries the SDK-built targeting grammar, and ``password`` is the
    sub-user gateway password. Put it at ``graph_config["loader_kwargs"]["proxy"]``
    (or let :func:`proxyhat_graph_config` do it for you).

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
    return {
        "server": f"{protocol}://{PROXYHAT_GATEWAY}:{port}",
        "username": gateway_username,
        "password": pw,
    }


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
    Handy for any tool that wants a single proxy URL string rather than the
    ``{server, username, password}`` dict.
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
    ``storage_state`` …) are kept. ``base_config`` is not mutated.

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
