"""Ban correlation helpers.

Correlates modsecurity blocks and crowdsec decisions into unified ban metrics.
"""
from __future__ import annotations

import logging
from typing import Dict, Optional

from .redis_store import RedisStore

LOG = logging.getLogger("bunkerweb_full_metrics.bans")


def correlate_and_record(store: RedisStore, minute_ts: int, modsec_count: int, crowdsec_count: int) -> None:
    """Record unified blocked requests and attribute sources.

    This increments unified counters and records source attribution.
    """
    try:
        total = modsec_count + crowdsec_count
        if total <= 0:
            return
        # unified counter
        store.add('blocked_requests_unified', minute_ts, float(total))
        # attribution
        if modsec_count:
            store.add('blocked_source_modsecurity', minute_ts, float(modsec_count))
        if crowdsec_count:
            store.add('blocked_source_crowdsec', minute_ts, float(crowdsec_count))
    except Exception as exc:
        LOG.exception("Failed to correlate bans: %s", exc)
