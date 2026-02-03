"""CrowdSec decision reader and metric emitter.

This module provides a light-weight, read-only parser for CrowdSec decision
sources. It supports reading a plaintext log file (/var/log/crowdsec.log) where
JSON lines may contain decisions, or reading a decisions DB path is noted (not
opening DB directly). This keeps behavior safe and read-only.
"""
from __future__ import annotations

import json
import logging
from typing import Callable, Dict, Generator, Optional

LOG = logging.getLogger("bunkerweb_full_metrics.crowdsec")


def iter_decisions_from_log(path: str):
    """Yield parsed JSON decision objects from a CrowdSec log file (one JSON per line).

    This is tolerant: non-JSON lines are ignored.
    """
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    yield obj
                except Exception:
                    continue
    except FileNotFoundError:
        LOG.warning("CrowdSec log not found at %s", path)
    except PermissionError:
        LOG.warning("Permission denied reading CrowdSec log at %s", path)
    except Exception as exc:
        LOG.exception("Unexpected error reading CrowdSec log %s: %s", path, exc)


def collect_from_log(path: str, emitter: Callable[[str, int, float, Dict], None]) -> None:
    """Parse decisions and emit ban metrics.

    Expected decision JSON may include fields like: "type", "ip", "duration", "scenario".
    We increment counters: crowdsec_total, crowdsec_active, crowdsec_by_scenario_{scenario}.
    """
    for obj in iter_decisions_from_log(path):
        ts = int(__import__('time').time()) // 60
        try:
            ip = obj.get('ip') or obj.get('value') or obj.get('target')
            src = obj.get('type') or obj.get('origin') or 'crowdsec'
            scenario = obj.get('scenario') or obj.get('parser') or 'unknown'
            duration = obj.get('duration', 0)
            # increment global counters
            emitter('crowdsec_total', ts, 1.0, {'scenario': scenario, 'source': src})
            # active bans: if duration > 0 treat as active
            if duration and int(duration) > 0:
                emitter('crowdsec_active', ts, 1.0, {'scenario': scenario, 'ip': ip})
            emitter(f'crowdsec_scenario_{scenario}', ts, 1.0, {'ip': ip})
            if ip:
                emitter(f'crowdsec_ip_{ip}', ts, 1.0, {'scenario': scenario})
        except Exception as exc:
            LOG.exception("Failed to process crowdsec decision: %s", exc)
