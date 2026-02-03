# BunkerWeb Graph Metrics Plugin

Collects HTTP traffic and security metrics for BunkerWeb, stores time-bucketed metrics in Redis, and exposes them via a small REST API plus an optional Chart.js-based UI.

## Features
- Requests per minute
- Blocked requests
- HTTP status codes distribution (2xx / 4xx / 5xx)
- Top client IPs (count-based)
- Average request latency
- Time-bucketed per-minute storage in Redis with TTL
- Fast JSON endpoints safe for UI polling

## Repo Structure
```
bunkerweb-graph-metrics/
├── plugin.json
├── plugin.py
├── metrics/
│   ├── collector.py
│   ├── redis_client.py
│   └── parsers.py
├── api/
│   └── routes.py
├── ui/
│   ├── index.html
│   ├── graphs.js
│   └── style.css
├── requirements.txt
├── README.md
├── LICENSE
└── .gitignore
```

## Installation

Clone into BunkerWeb's plugins directory:

```bash
git clone https://github.com/<user>/bunkerweb-graph-metrics /opt/bunkerweb/plugins/bunkerweb-graph-metrics
```

Then ensure BunkerWeb loads the plugin module (BunkerWeb should import `plugin.py` and call `get_blueprint()` or `create_blueprint()`).

## Non-Docker run (development)

1. Install dependencies in a virtualenv:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Run a simple Flask app to mount the plugin for manual test (example):

```python
from flask import Flask
from plugin import create_blueprint

app = Flask(__name__)
app.register_blueprint(create_blueprint(redis_url='redis://localhost:6379/0'))

if __name__ == '__main__':
    app.run(port=5001)
```

## Docker example

Create a small Dockerfile that runs your BunkerWeb instance and mounts the plugin into `/opt/bunkerweb/plugins`. Ensure Redis is reachable from the container.

## Configuration
- GRAPH_METRICS_REDIS: Redis connection URL (env)
- Retention: default 30 days; override in code if needed

## API Endpoints
- GET /plugin/graph_metrics/health
- GET /plugin/graph_metrics/metrics
- GET /plugin/graph_metrics/metrics/history?metric=NAME&start=ISO&end=ISO&resolution=minute|hour

Responses are JSON and designed to be light and fast (<50ms typical with healthy Redis).

## UI
Visit `/plugin/graph_metrics/` to open the Chart.js-based UI (auto-refresh every 5s).

## Fail-safety
- If Redis is unavailable, plugin falls back to an in-memory buffer for recent minutes and returns best-effort responses instead of crashing.
- All Redis errors are logged. Endpoints return 503 when appropriate.

## Development notes & TODOs
- TODO: integrate with Prometheus (export metrics) and provide Grafana dashboards.
- TODO: implement sorted set for top IPs instead of per-IP metric polling.

## Security considerations
- The UI and API are intentionally minimal and do not bypass BunkerWeb authentication; mount the plugin under the main application's auth-protected routes.
- Avoid exposing the plugin on a public network without proper access controls.
- Input validation: the history API validates timestamps and range sizes to prevent heavy queries.
- Do not run Redis without authentication in production; use TLS and network-level controls.

## License
MIT
