# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/).

## [0.3.0] - 2026-12-19

### Fixed
- Google and YouTube no longer hang: `proxyhat_proxy()` / `proxyhat_graph_config()` point the browser at a local forwarder (`127.0.0.1:<port>`, no password) that adds the gateway login, instead of handing the login to Playwright, which stalls those navigations (microsoft/playwright#40194). Checked through the real gateway with ScrapeGraphAI 2.3.1's proxy parser and Playwright Chromium: Google and YouTube open in 2-6 s over HTTP and SOCKS5, where 0.2 timed out after 30 s.

### Changed
- `proxyhat_proxy()` returns `{"server": "127.0.0.1:<port>"}` (no `username`/`password`).
- Requires `proxyhat>=0.5,<0.6` (the forwarder).
- **Breaking for remote browsers:** a browser in another container or on another host cannot reach `127.0.0.1`; set `PROXYHAT_LOCAL_FORWARDER=0` to get the 0.2 behaviour (gateway and login in the config).

### Added
- `release_proxy(config_or_proxy)` stops the forwarder behind a `proxyhat_graph_config()` or `proxyhat_proxy()` result; it takes `server` out of the dict, so a second release is a no-op.

## [0.2.0] - 2026-12-16

- Requires `proxyhat>=0.3.0,<0.4`. The SDK now returns `socks5h://` for SOCKS5, so hostnames resolve at the gateway; auto-pick also skips `provisioning` sub-users.
### Fixed
- Sub-user auto-pick now only considers `lifecycle_status == "active"` sub-users, skips `provisioning` ones, and treats a traffic cap as binding only when `is_traffic_limited` is set (`traffic_limit == 0` on a limited sub-user means no traffic, never unlimited).
- `city` without `region` now raises a clear `ValueError` instead of building a username the gateway cannot resolve.

### Changed
- README: valid region/city example (`california` / `los_angeles`), a "Parallel use" note (one `sid` per worker; one sid saturates at ~4-5 parallel tunnels), 195+ countries, deep link to the gateway docs; added `AGENTS.md`.
- Upper bounds on upstream dependency ranges at the next major (verified against the latest upstream release in CI).
- `requires-python` raised to `>=3.12` to match upstream scrapegraphai; CI matrix and compat job updated.
- compat.yml: keepalive step re-enables the workflow on every run so GitHub's 60-day inactivity auto-disable cannot silence the watchdog.

