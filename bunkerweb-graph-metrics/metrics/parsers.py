"""Parsing and aggregation helpers for metric buckets."""
from __future__ import annotations

from typing import Dict, Iterable, List, Tuple

from .redis_client import Bucket


def aggregate_minutes_to_resolution(
    data: Dict[int, Bucket], resolution: int
) -> List[Dict[str, object]]:
    """Aggregate per-minute buckets into larger resolution windows.

    Args:
        data: Mapping minute_ts -> Bucket
        resolution: number of minutes per output bucket (e.g., 1 for minute, 60 for hour)

    Returns:
        List of dicts: {"minute_ts": int, "count": int, "avg": float, "min": float, "max": float}
    """
    if resolution <= 1:
        # Serialize minute buckets directly
        out = []
        for minute_ts in sorted(data.keys()):
            b = data[minute_ts]
            avg = (b.sum / b.count) if b.count else 0.0
            out.append({"minute_ts": minute_ts, "count": b.count, "avg": avg, "min": (b.min if b.count else 0.0), "max": (b.max if b.count else 0.0)})
        return out

    # group by window start
    buckets: Dict[int, Bucket] = {}
    for minute_ts, b in data.items():
        window = minute_ts - (minute_ts % resolution)
        if window not in buckets:
            buckets[window] = Bucket()
        wb = buckets[window]
        wb.sum += b.sum
        wb.count += b.count
        if b.count:
            if b.min < wb.min:
                wb.min = b.min
            if b.max > wb.max:
                wb.max = b.max
    out = []
    for window in sorted(buckets.keys()):
        wb = buckets[window]
        avg = (wb.sum / wb.count) if wb.count else 0.0
        out.append({"minute_ts": window, "count": wb.count, "avg": avg, "min": (wb.min if wb.count else 0.0), "max": (wb.max if wb.count else 0.0)})
    return out
