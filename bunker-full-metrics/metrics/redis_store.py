"""Redis storage helpers for time-bucketed metrics.

Provides RedisStore with per-minute bucket writes/reads and isolated key prefixes.
"""
from __future__ import annotations

import logging
import time
from typing import Dict, Optional

import redis

LOG = logging.getLogger("bunkerweb_full_metrics.redis")

DEFAULT_RETENTION_SECONDS = 90 * 24 * 3600  # 90 days
KEY_PREFIX = "fw"


class RedisStore:
    """Simple Redis wrapper that stores per-minute metric buckets.

    Key schema:
      - {KEY_PREFIX}:traffic:{metric}:{minute_ts} -> HASH(sum,count,min,max)
      - {KEY_PREFIX}:bans:global -> HASH(ip -> count)
    """

    def __init__(self, url: str, retention: int = DEFAULT_RETENTION_SECONDS) -> None:
        self.url = url
        self.retention = retention
        self.logger = LOG
        self._client: Optional[redis.Redis] = None
        try:
            self._client = redis.from_url(url, socket_connect_timeout=2)
            self._client.ping()
            self.logger.info("Connected to Redis at %s", url)
        except Exception as exc:
            self._client = None
            self.logger.error("Redis unavailable at %s: %s", url, exc)

    def healthy(self) -> bool:
        if not self._client:
            return False
        try:
            return self._client.ping()
        except Exception:
            return False

    def _minute_key(self, metric: str, minute_ts: int) -> str:
        return f"{KEY_PREFIX}:traffic:{metric}:{minute_ts}"

    def add(self, metric: str, minute_ts: int, value: float) -> None:
        """Add a numeric value to a per-minute bucket.

        Stores sum/count and updates min/max fields. Best-effort when Redis down.
        """
        if not self._client:
            # graceful no-op; in production we'd buffer
            self.logger.warning("Redis not available: skipping write for %s", metric)
            return
        key = self._minute_key(metric, minute_ts)
        try:
            pipe = self._client.pipeline()
            pipe.hincrbyfloat(key, "sum", float(value))
            pipe.hincrby(key, "count", 1)
            pipe.expire(key, self.retention)
            pipe.execute()
            # best-effort min/max update
            try:
                cur_min = self._client.hget(key, "min")
                if cur_min is None or float(cur_min) > value:
                    self._client.hset(key, "min", float(value))
                cur_max = self._client.hget(key, "max")
                if cur_max is None or float(cur_max) < value:
                    self._client.hset(key, "max", float(value))
            except Exception:
                self.logger.debug("min/max update failed for %s", key)
        except Exception as exc:
            self.logger.error("Failed to write metric %s: %s", metric, exc)

    def incr_ban(self, ip: str, source: str) -> None:
        if not self._client:
            self.logger.warning("Redis not available: skipping ban record for %s", ip)
            return
        try:
            key = f"{KEY_PREFIX}:bans:global"
            self._client.hincrby(key, ip, 1)
            # set TTL on bans key
            self._client.expire(key, self.retention)
            # also increment by-source
            sk = f"{KEY_PREFIX}:bans:by_source:{source}"
            self._client.hincrby(sk, ip, 1)
            self._client.expire(sk, self.retention)
        except Exception as exc:
            self.logger.error("Failed to record ban for %s: %s", ip, exc)

    def get_time_series(self, metric: str, start_min: int, end_min: int) -> Dict[int, Dict[str, float]]:
        """Return per-minute bucket values between start_min and end_min inclusive.

        Returns mapping minute_ts -> {sum,count,min,max}
        """
        out = {}
        if not self._client:
            self.logger.warning("Redis not available: cannot read series for %s", metric)
            return out
        keys = [self._minute_key(metric, t) for t in range(start_min, end_min + 1)]
        try:
            pipe = self._client.pipeline()
            for k in keys:
                pipe.hgetall(k)
            raws = pipe.execute()
            for i, raw in enumerate(raws):
                minute = start_min + i
                if not raw:
                    continue
                try:
                    # redis returns bytes -> decode where necessary
                    def _get(field):
                        v = raw.get(field.encode()) or raw.get(field)
                        return float(v.decode() if isinstance(v, bytes) else v) if v else 0.0
                    s = _get('sum')
                    c = int(_get('count'))
                    mn = _get('min')
                    mx = _get('max')
                    out[minute] = {'sum': s, 'count': c, 'min': mn, 'max': mx}
                except Exception as exc:
                    self.logger.error("Error parsing redis bucket for %s: %s", keys[i], exc)
            return out
        except Exception as exc:
            self.logger.error("Redis read failed: %s", exc)
            return {}

    def get_bans_summary(self, top_n: int = 10) -> Dict[str, object]:
        """Return a simple bans summary: total unique ban sources and top N IPs."""
        if not self._client:
            return {"total": 0, "top": []}
        try:
            key = f"{KEY_PREFIX}:bans:global"
            data = self._client.hgetall(key)
            items = []
            total = 0
            for ipb, countb in data.items():
                ip = ipb.decode() if isinstance(ipb, bytes) else str(ipb)
                count = int(countb.decode() if isinstance(countb, bytes) else countb)
                items.append((ip, count))
                total += count
            items.sort(key=lambda x: x[1], reverse=True)
            top = [{"ip": ip, "count": c} for ip, c in items[:top_n]]
            return {"total": total, "top": top}
        except Exception as exc:
            self.logger.error("Failed to fetch bans summary: %s", exc)
            return {"total": 0, "top": []}
