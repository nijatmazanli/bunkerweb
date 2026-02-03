"""Flask routes for the graph metrics plugin."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request, send_from_directory, current_app

from metrics.redis_client import RedisClient
from metrics.parsers import aggregate_minutes_to_resolution

LOG = logging.getLogger("bunkerweb_graph_metrics.api")


def _iso_to_minute_ts(iso: str) -> Optional[int]:
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp()) // 60
    except Exception:
        return None


def register_routes(bp: Blueprint, redis_client: RedisClient) -> None:
    """Register blueprint routes using provided Redis client."""

    @bp.route("/health", methods=["GET"])  # GET /plugin/graph_metrics/health
    def health() -> Any:
        redis_ok = redis_client.healthy()
        status = 200 if redis_ok else 503
        resp = {"ok": redis_ok, "redis": "available" if redis_ok else "unavailable"}
        return jsonify(resp), status

    @bp.route("/metrics", methods=["GET"])  # GET /plugin/graph_metrics/metrics
    def metrics_list() -> Any:
        # For performance we return a small curated set of known metrics
        # In a more dynamic implementation we'd list keys from Redis.
        now_min = int(time.time()) // 60
        known = [
            {"name": "requests_per_minute", "last_min": now_min},
            {"name": "blocked_requests", "last_min": now_min},
            {"name": "status_2xx", "last_min": now_min},
            {"name": "status_4xx", "last_min": now_min},
            {"name": "status_5xx", "last_min": now_min},
            {"name": "latency_ms", "last_min": now_min},
        ]
        return jsonify({"metrics": known})

    @bp.route("/metrics/history", methods=["GET"])  # GET /plugin/graph_metrics/metrics/history
    def metrics_history() -> Any:
        """Query parameters:
        - metric: metric name
        - start: ISO8601 timestamp (inclusive)
        - end: ISO8601 timestamp (inclusive)
        - resolution: minute|hour (optional, default=minute)
        """
        metric = request.args.get("metric")
        start_iso = request.args.get("start")
        end_iso = request.args.get("end")
        resolution = request.args.get("resolution", "minute")

        if not metric or not start_iso or not end_iso:
            return jsonify({"error": "metric, start and end are required"}), 400

        start_min = _iso_to_minute_ts(start_iso)
        end_min = _iso_to_minute_ts(end_iso)
        if start_min is None or end_min is None:
            return jsonify({"error": "invalid ISO timestamp"}), 400
        if end_min < start_min:
            return jsonify({"error": "end must be >= start"}), 400

        # resolution mapping
        if resolution == "minute":
            res_minutes = 1
        elif resolution == "hour":
            res_minutes = 60
        else:
            return jsonify({"error": "unsupported resolution"}), 400

        # Cap range to reasonable bounds to keep responses small (e.g., 7 days)
        max_minutes = 7 * 24 * 60
        if end_min - start_min > max_minutes:
            return jsonify({"error": "range too large (max 7 days)"}), 400

        # Fetch data from RedisClient
        try:
            data = redis_client.get_range(metric, start_min, end_min)
            series = aggregate_minutes_to_resolution(data, res_minutes)
            return jsonify({"metric": metric, "series": series})
        except Exception as exc:
            LOG.exception("Failed to fetch history for %s: %s", metric, exc)
            return jsonify({"error": "internal error"}), 500

    # Serve UI static files (index, css, js) under /plugin/graph_metrics/static/
    @bp.route('/static/<path:filename>')
    def static_files(filename: str) -> Any:
        # determine plugin root directory relative to this file
        import os
        root = os.path.join(os.path.dirname(__file__), '..', 'ui')
        return send_from_directory(root, filename)

    @bp.route('/', methods=['GET'])
    def ui_index() -> Any:
        import os
        root = os.path.join(os.path.dirname(__file__), '..', 'ui')
        return send_from_directory(root, 'index.html')
