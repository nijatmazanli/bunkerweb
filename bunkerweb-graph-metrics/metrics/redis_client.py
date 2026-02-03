"""Redis client wrapper with safe fallback to in-memory store.

This module provides a RedisClient class that abstracts reads/writes and
fails safely to an in-memory fallback if Redis is unavailable.
"""
from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Deque, Dict, Optional, Tuple

import redis

LOG = logging.getLogger("bunkerweb_graph_metrics.redis")

# Retention: keep per-minute buckets for 30 days (in seconds)
DEFAULT_RETENTION_SECONDS = 30 * 24 * 3600


@dataclass
class Bucket:
    sum: float = 0.0
    count: int = 0
    min: float = float("inf")
    max: float = float("-inf")

    def add(self, value: float) -> None:
        self.sum += value
        self.count += 1
        if value < self.min:
            self.min = value
        if value > self.max:
            self.max = value

    def to_dict(self) -> Dict[str, str]:
        return {
            "sum": str(self.sum),
            "count": str(self.count),
            "min": str(self.min) if self.count else "0",
            "max": str(self.max) if self.count else "0",
        }


class InMemoryFallback:
    """Simple in-memory per-minute buckets with fixed retention.

    Not meant for long-term storage; used only when Redis is down.
    """

    def __init__(self, retention_seconds: int = DEFAULT_RETENTION_SECONDS) -> None:
        self.retention = retention_seconds
        self.lock = threading.Lock()
        # keys -> deque of (minute_ts, Bucket)
        self.store: Dict[str, Deque[Tuple[int, Bucket]]] = defaultdict(deque)

    def _trim(self, key: str) -> None:
        cutoff = int(time.time()) - self.retention
        dq = self.store[key]
        while dq and dq[0][0] < cutoff:
            dq.popleft()

    def add(self, key: str, minute_ts: int, value: float) -> None:
        with self.lock:
            dq = self.store[key]
            if dq and dq[-1][0] == minute_ts:
                dq[-1][1].add(value)
            else:
                b = Bucket()
                b.add(value)
                dq.append((minute_ts, b))
            self._trim(key)

    def get_range(self, key: str, start_min: int, end_min: int) -> Dict[int, Bucket]:
        out: Dict[int, Bucket] = {}
        with self.lock:
            dq = self.store.get(key, deque())
            for minute_ts, bucket in dq:
                if start_min <= minute_ts <= end_min:
                    out[minute_ts] = bucket
        return out


class RedisClient:
    """Wrapper over redis-py that provides per-minute bucket helpers.

    Key schema: graph_metrics:{metric}:{YYYYMMDDHHMM}
    Each bucket is stored as a hash with fields sum, count, min, max.
    """

    def __init__(self, url: str, retention: int = DEFAULT_RETENTION_SECONDS) -> None:
        self.url = url
        self.retention = retention
        self.logger = LOG
        self._client: Optional[redis.Redis] = None
        self._fallback = InMemoryFallback(retention)
        try:
            self._client = redis.from_url(url, socket_connect_timeout=2)
            # quick ping to verify connectivity
            self._client.ping()
            self.logger.info("Connected to Redis at %s", url)
        except Exception as exc:
            self._client = None
            self.logger.error("Redis unavailable at %s: %s", url, exc)

    def healthy(self) -> bool:
        """Return True if Redis appears healthy."""
        if not self._client:
            return False
        try:
            return self._client.ping()
        except Exception:
            return False

    @staticmethod
    def minute_key(metric: str, minute_ts: int) -> str:
        # Use minute timestamp (epoch // 60) for compact keys
        return f"graph_metrics:{metric}:{minute_ts}"

    def add_metric(self, metric: str, minute_ts: int, value: float) -> None:
        """Add a value to a metric bucket for minute_ts (int minute epoch).

        This operation will attempt Redis first and fall back to memory on error.
        """
        key = self.minute_key(metric, minute_ts)
        if self._client:
            try:
                pipe = self._client.pipeline()
                # HINCRBYFLOAT for sum
                pipe.hincrbyfloat(key, "sum", float(value))
                pipe.hincrby(key, "count", 1)
                # Update min and max safely using Lua fallback or simple GET/SET
                # We'll use WATCH/MULTI to avoid race in simplistic form
                # For performance, we accept eventual consistency here.
                # Set expiry
                pipe.expire(key, self.retention)
                pipe.execute()
                # For min/max we do a best-effort approach
                try:
                    current_min = self._client.hget(key, "min")
                    if current_min is None or float(current_min) > value:
                        self._client.hset(key, "min", float(value))
                    current_max = self._client.hget(key, "max")
                    if current_max is None or float(current_max) < value:
                        self._client.hset(key, "max", float(value))
                except Exception:
                    # ignore min/max best-effort failures
                    self.logger.debug("best-effort min/max update failed for %s", key)
                return
            except Exception as exc:
                self.logger.error("Redis write failed for %s: %s", key, exc)
                # fallback to memory below
        # Fallback
        self._fallback.add(key, minute_ts, value)

    def get_range(self, metric: str, start_min: int, end_min: int) -> Dict[int, Bucket]:
        """Return mapping minute_ts -> Bucket for the given range.

        If Redis is unavailable, return data from fallback.
        """
        if self._client and self.healthy():
            results: Dict[int, Bucket] = {}
            pipe = self._client.pipeline()
            keys = [self.minute_key(metric, t) for t in range(start_min, end_min + 1)]
            try:
                for k in keys:
                    pipe.hgetall(k)
                raw = pipe.execute()
                for i, fields in enumerate(raw):
                    minute_ts = start_min + i
                    if not fields:
                        continue
                    try:
                        s = float(fields.get(b"sum", b"0").decode()) if isinstance(fields.get(b"sum"), bytes) else float(fields.get("sum", 0))
                        c = int(fields.get(b"count", 0))
                        mn = float(fields.get(b"min", 0))
                        mx = float(fields.get(b"max", 0))
                        b = Bucket(sum=s, count=c, min=mn if c else float("inf"), max=mx if c else float("-inf"))
                        results[minute_ts] = b
                    except Exception as exc:
                        self.logger.error("Error parsing bucket for %s: %s", keys[i], exc)
                return results
            except Exception as exc:
                self.logger.error("Redis read failed: %s", exc)
                # fallback to memory
        # Fallback
        key = self.minute_key(metric, 0)  # fallback store keys include minute in deque entries
        # InMemoryFallback expects the same key format used when adding
        # We'll reconstruct using metric key form but InMemoryFallback stores keys with full minute key
        # So instead iterate expected minute keys
        out = {}
        for t in range(start_min, end_min + 1):
            k = self.minute_key(metric, t)
            fb = self._fallback.get_range(k, t, t)
            if t in fb:
                out[t] = fb[t]
        return out
