"""BunkerWeb Graph Metrics plugin entry point.

Provides a Flask Blueprint that can be mounted by BunkerWeb.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

from flask import Blueprint

from metrics.redis_client import RedisClient
from api.routes import register_routes

LOG = logging.getLogger("bunkerweb_graph_metrics")


def create_blueprint(redis_url: Optional[str] = None) -> Blueprint:
    """Create and return the plugin Blueprint.

    Args:
        redis_url: Optional Redis connection URL. If not provided, read from
            environment variable GRAPH_METRICS_REDIS or default to localhost.

    Returns:
        Configured Flask Blueprint ready to be registered.
    """
    # Configure logging
    logging.basicConfig(level=logging.INFO)

    # Resolve Redis URL
    redis_url = redis_url or os.environ.get("GRAPH_METRICS_REDIS", "redis://localhost:6379/0")

    # Initialize Redis client (the implementation handles fallback)
    redis_client = RedisClient(redis_url)

    bp = Blueprint("graph_metrics", __name__, url_prefix="/plugin/graph_metrics")

    register_routes(bp, redis_client)

    LOG.info("Graph Metrics plugin blueprint created (redis=%s)", redis_url)

    return bp


# For BunkerWeb plugin systems that import the module and call `get_blueprint()`
def get_blueprint() -> Blueprint:
    """Compatibility helper used by BunkerWeb to load plugins.

    Returns:
        A Flask Blueprint exposing the plugin's routes.
    """
    return create_blueprint()
