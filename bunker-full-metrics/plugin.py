"""BunkerWeb Full Metrics plugin entry point.

Creates a Flask Blueprint exposing metrics endpoints and starts background
workers for parsing ModSecurity and CrowdSec sources.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from flask import Blueprint

from metrics.redis_store import RedisStore
from api.routes import register_routes

LOG = logging.getLogger("bunkerweb_full_metrics")


def create_blueprint(redis_url: Optional[str] = None) -> Blueprint:
    """Create and return the plugin Blueprint.

    Args:
        redis_url: Optional Redis connection URL. If not provided, read from
            environment variable FULL_METRICS_REDIS or default to localhost.
    Returns:
        Flask Blueprint.
    """
    logging.basicConfig(level=logging.INFO)
    redis_url = redis_url or os.environ.get("FULL_METRICS_REDIS", "redis://localhost:6379/0")

    store = RedisStore(redis_url)

    bp = Blueprint("full_metrics", __name__, url_prefix="/plugin/full_metrics")
    register_routes(bp, store)

    LOG.info("Full Metrics plugin initialized (redis=%s)", redis_url)
    return bp


def get_blueprint() -> Blueprint:
    """Compatibility helper used by BunkerWeb to load plugins."""
    return create_blueprint()
