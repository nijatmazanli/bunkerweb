"""Traffic metrics collector helpers."""
from __future__ import annotations

import logging
import time
from typing import Optional

from .redis_store import RedisStore

LOG = logging.getLogger("bunkerweb_full_metrics.traffic")


def _current_minute() -> int:
    return int(time.time()) // 60


def record_request(
    store: RedisStore,
    status: int,
    host: Optional[str],
    latency_ms: float,
    client_ip: Optional[str] = None,
) -> None:
    """Record traffic-related metrics into the Redis store.

    This writes:
      - requests_per_minute (count)
      - requests_per_host:{host} (count)
      - status_2xx/3xx/4xx/5xx (count)
      - latency_ms (sum/count/min/max)
      - client_ip_{ip} (count)
    """
    minute = _current_minute()
    try:
        store.add("requests_per_minute", minute, 1.0)
        if host:
            store.add(f"requests_per_host_{host}", minute, 1.0)
        # status buckets
        if 200 <= status < 300:
            store.add("status_2xx", minute, 1.0)
        elif 300 <= status < 400:
            store.add("status_3xx", minute, 1.0)
        elif 400 <= status < 500:
            store.add("status_4xx", minute, 1.0)
        elif 500 <= status < 600:
            store.add("status_5xx", minute, 1.0)
        # latency metric (store ms value)
        store.add("latency_ms", minute, float(latency_ms))
        if client_ip:
            store.add(f"client_ip_{client_ip}", minute, 1.0)
    except Exception as exc:
        LOG.exception("Failed to record traffic: %s", exc)
