"""Scrape a page through a sticky ProxyHat residential IP with ScrapeGraphAI.

Prereqs:
    pip install scrapegraphai-proxyhat scrapegraphai
    export PROXYHAT_API_KEY=ph_your_api_key   # or PROXYHAT_USERNAME / PROXYHAT_PASSWORD
    export OPENAI_API_KEY=sk-...

proxyhat_graph_config() takes your normal graph_config and drops a geo-targeted
residential proxy into loader_kwargs.proxy — your llm/verbose/etc. are preserved.
"""

from scrapegraphai.graphs import SmartScraperGraph

from scrapegraphai_proxyhat import proxyhat_graph_config

graph_config = proxyhat_graph_config(
    {
        "llm": {"model": "openai/gpt-4o-mini"},
        "verbose": True,
    },
    country="us",        # sticky US residential IP for the whole scrape (default sticky="30m")
    # sticky=False,      # uncomment for a fresh IP per connection
    # region="california", city="los_angeles", filter="high",
)

scraper = SmartScraperGraph(
    prompt="List every project with its title and description.",
    source="https://perinim.github.io/projects/",
    config=graph_config,
)
print(scraper.run())
