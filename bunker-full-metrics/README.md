# BunkerWeb Full Metrics Plugin

Aggregates HTTP traffic, ModSecurity events, and CrowdSec decisions into Redis and exposes metrics via a lightweight REST API and a Chart.js UI.

## Features
- Traffic: requests/min, per-host, status codes, latency, top IPs
- ModSecurity: alerts total, per-rule counts, severity, blocked/allowed
- CrowdSec: total/active bans, bans per scenario, bans per IP
- Unified blocked requests counter with source attribution (modsecurity / crowdsec)
- Time-bucketed per-minute storage in Redis (configurable TTL)

## Quick Install (bare-metal)

Clone:

```bash
git clone https://github.com/<user>/bunkerweb-full-metrics /opt/bunkerweb/plugins/bunker-full-metrics
cd /opt/bunkerweb/plugins/bunker-full-metrics
sudo ./installer.sh
```

The installer attempts to verify Redis connectivity and will advise about missing CrowdSec/ModSecurity logs.

## Docker

Mount the plugin into your BunkerWeb container under `/opt/bunkerweb/plugins` and ensure Redis and optional CrowdSec sockets are reachable.

## Configuration
- `FULL_METRICS_REDIS` environment variable to override Redis URL (default: redis://localhost:6379/0)
- ModSecurity audit log path is assumed `/var/log/modsecurity/audit.log` but you can modify the path in `metrics/modsecurity.py` usage.
- CrowdSec log path is assumed `/var/log/crowdsec.log` for file-based integration.

## API Endpoints
- GET `/plugin/full_metrics/health` - plugin health
- GET `/plugin/full_metrics/traffic` - ?metric=&start=&end=
- GET `/plugin/full_metrics/modsecurity` - ?start=&end=
- GET `/plugin/full_metrics/crowdsec` - ?start=&end=
- GET `/plugin/full_metrics/bans` - active bans summary

Responses are JSON and optimized for polling.

## CrowdSec integration
- The plugin reads decision-like entries from `/var/log/crowdsec.log` if present.
- Optionally, implement a CrowdSec API client to pull live decisions.

## ModSecurity integration
- The plugin reads `/var/log/modsecurity/audit.log` in read-only mode and extracts rule IDs, severity, and actions.
- Parsing is tolerant; ensure audit logging is enabled in ModSecurity.

## Security considerations
- Read-only log parsing, no shell execution from API.
- Redis keys are prefixed with `fw:`.
- Protect plugin endpoints behind application authentication or network ACLs.

## TODO
- Add Prometheus exporter and Grafana dashboards
- Implement a robust long-running collector with backpressure and buffering
- Replace file-based CrowdSec parsing with the CrowdSec local API client

## License
MIT
