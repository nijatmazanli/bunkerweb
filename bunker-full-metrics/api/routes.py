"""Flask routes for the full metrics plugin."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from metrics.redis_store import RedisStore

LOG = logging.getLogger("bunkerweb_full_metrics.api")


def _iso_to_minute_ts(iso: str) -> int:
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp()) // 60


def register_routes(bp: Blueprint, store: RedisStore) -> None:
    @bp.route('/health', methods=['GET'])
    def health() -> Any:
        redis_ok = store.healthy()
        status = 200 if redis_ok else 503
        resp = {
            'redis': 'ok' if redis_ok else 'down',
            'modsecurity_log': 'configured',
            'crowdsec': 'configured',
            'now': datetime.now(timezone.utc).isoformat(),
        }
        return jsonify(resp), status

    @bp.route('/traffic', methods=['GET'])
    def traffic() -> Any:
        metric = request.args.get('metric', 'requests_per_minute')
        start = request.args.get('start')
        end = request.args.get('end')
        if not start or not end:
            end_min = int(time.time()) // 60
            start_min = end_min - (5 * 60)
        else:
            start_min = _iso_to_minute_ts(start)
            end_min = _iso_to_minute_ts(end)
        data = store.get_time_series(metric, start_min, end_min)
        series = []
        for minute in range(start_min, end_min + 1):
            v = data.get(minute, {'sum': 0.0, 'count': 0})
            series.append({'minute': minute, 'sum': v.get('sum', 0.0), 'count': v.get('count', 0)})
        return jsonify({'metric': metric, 'series': series})

    @bp.route('/modsecurity', methods=['GET'])
    def modsecurity() -> Any:
        # return basic modsecurity aggregates
        start = request.args.get('start')
        end = request.args.get('end')
        if not start or not end:
            end_min = int(time.time()) // 60
            start_min = end_min - (60)
        else:
            start_min = _iso_to_minute_ts(start)
            end_min = _iso_to_minute_ts(end)
        data = store.get_time_series('modsec_alerts_total', start_min, end_min)
        series = [{'minute': m, 'count': int(d.get('sum', 0))} for m, d in data.items()]
        return jsonify({'series': series})

    @bp.route('/crowdsec', methods=['GET'])
    def crowdsec() -> Any:
        start = request.args.get('start')
        end = request.args.get('end')
        if not start or not end:
            end_min = int(time.time()) // 60
            start_min = end_min - (60)
        else:
            start_min = _iso_to_minute_ts(start)
            end_min = _iso_to_minute_ts(end)
        data = store.get_time_series('crowdsec_total', start_min, end_min)
        series = [{'minute': m, 'count': int(d.get('sum', 0))} for m, d in data.items()]
        return jsonify({'series': series})

    @bp.route('/bans', methods=['GET'])
    def bans() -> Any:
        summary = store.get_bans_summary()
        return jsonify(summary)

