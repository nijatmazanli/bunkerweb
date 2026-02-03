"""Metric collector helpers.

Provide non-blocking helpers to record metrics. The primary entry point is
`record_request(metric_client, status_code, client_ip, latency_ms, blocked)`
which updates per-minute buckets for various metrics.
"""
from __future__ import annotations

import logging
import time
from typing import Dict

from .redis_client import RedisClient

LOG = logging.getLogger("bunkerweb_graph_metrics.collector")


def _current_minute() -> int:
    """Return current minute epoch (seconds // 60) as int."""
    return int(time.time()) // 60


def record_request(
    redis_client: RedisClient,
    status_code: int,
    client_ip: str,
    latency_ms: float,
    blocked: bool = False,
) -> None:
    """Record a single HTTP request into multiple metrics.

    This function is quick and non-blocking (delegates to RedisClient which
    performs best-effort writes and falls back to memory).

    Metrics recorded:
      - requests_per_minute (count)
      - blocked_requests (count)
      - status_code_{2xx|4xx|5xx} (count)
      - client_ip:{ip} (count)
      - latency_ms (aggregated sum/count/min/max)

    Args:
        redis_client: RedisClient instance.
        status_code: HTTP status code returned.
        client_ip: Client IP address.
        latency_ms: Request latency in milliseconds.
        blocked: Whether request was blocked by security rules.
    """
    minute_ts = _current_minute()

    try:
        # requests per minute
        redis_client.add_metric("requests_per_minute", minute_ts, 1.0)

        # blocked
        if blocked:
            redis_client.add_metric("blocked_requests", minute_ts, 1.0)

        # status code buckets
        if 200 <= status_code < 300:
            redis_client.add_metric("status_2xx", minute_ts, 1.0)
        elif 400 <= status_code < 500:
            redis_client.add_metric("status_4xx", minute_ts, 1.0)
        elif 500 <= status_code < 600:
            redis_client.add_metric("status_5xx", minute_ts, 1.0)

        # client IP counts stored per-ip metric (prefix client_ip_)
        ip_key = f"client_ip_{client_ip}"
        redis_client.add_metric(ip_key, minute_ts, 1.0)

        # latency metric stored under latency_ms (we add actual ms value)
        redis_client.add_metric("latency_ms", minute_ts, float(latency_ms))
    except Exception as exc:
        LOG.exception("Failed to record request metric: %s", exc)
