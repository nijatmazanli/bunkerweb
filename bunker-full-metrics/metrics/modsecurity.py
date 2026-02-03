"""ModSecurity audit log parser and metric emitter.

Reads ModSecurity audit log in read-only mode and yields normalized events.
This parser is conservative and tolerant of partial blocks.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Generator, List, Optional

LOG = logging.getLogger("bunkerweb_full_metrics.modsecurity")


@dataclass
class ModsecEvent:
    timestamp_iso: str
    minute_ts: int
    client_ip: Optional[str]
    rule_id: Optional[str]
    severity: Optional[int]
    action: Optional[str]
    matched_data: Optional[str]


def parse_audit_log_block(block: List[str]) -> Optional[ModsecEvent]:
    """Parse a single ModSecurity audit log transaction block into ModsecEvent.

    We look for lines that contain client IP, timestamp, rule id ("Rule"), and action.
    This is intentionally tolerant; return None if parsing fails.
    """
    try:
        ts = None
        ip = None
        rule = None
        sev = None
        action = None
        matched = None
        for line in block:
            if line.startswith("--"):
                continue
            # timestamp lines often contain "Message:"
            if "Date:" in line and not ts:
                ts = line.split("Date:", 1)[1].strip()
            if "Client IP" in line and not ip:
                ip = line.split(":", 1)[1].strip()
            if "Rule" in line and not rule:
                # e.g., "RuleId: 12345"
                parts = line.split(":")
                if len(parts) >= 2:
                    rule = parts[-1].strip()
            if "severity" in line.lower() and not sev:
                try:
                    sev = int(''.join(ch for ch in line if ch.isdigit()))
                except Exception:
                    sev = None
            if "Action:" in line and not action:
                action = line.split(":", 1)[1].strip()
            if "Matched" in line and not matched:
                matched = line
        if not ts:
            return None
        # convert ts to minute epoch conservatively (try parsing ISO)
        from datetime import datetime, timezone
        try:
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            minute_ts = int(dt.timestamp()) // 60
        except Exception:
            minute_ts = int(__import__('time').time()) // 60
        return ModsecEvent(timestamp_iso=ts, minute_ts=minute_ts, client_ip=ip, rule_id=rule, severity=sev, action=action, matched_data=matched)
    except Exception as exc:
        LOG.exception("Failed to parse modsecurity block: %s", exc)
        return None


def iter_audit_log(path: str) -> Generator[List[str], None, None]:
    """Yield audit log blocks (as list of lines) from the given path.

    This is a simple, read-only generator that yields blocks separated by lines
    that start with -- or similar separators used by ModSecurity.
    """
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
            block: List[str] = []
            for line in fh:
                line = line.rstrip('\n')
                if line.startswith('--'):
                    if block:
                        yield block
                        block = []
                    # separators may be part of next block header
                    continue
                block.append(line)
            if block:
                yield block
    except FileNotFoundError:
        LOG.warning("ModSecurity audit log not found at %s", path)
    except PermissionError:
        LOG.warning("Permission denied reading ModSecurity audit log at %s", path)
    except Exception as exc:
        LOG.exception("Unexpected error reading ModSecurity audit log %s: %s", path, exc)


def collect_from_audit_log(path: str, emitter) -> None:
    """Collect events from audit log and emit metrics via emitter function.

    emitter should be callable like emitter(metric_name: str, minute_ts: int, value: float, labels: dict)
    """
    for block in iter_audit_log(path):
        evt = parse_audit_log_block(block)
        if not evt:
            continue
        # increment total alerts
        emitter('modsec_alerts_total', evt.minute_ts, 1.0, {'rule': evt.rule_id or 'unknown', 'severity': str(evt.severity) if evt.severity is not None else '0'})
        # mark blocked vs allowed
        if evt.action and 'deny' in evt.action.lower():
            emitter('modsec_blocked', evt.minute_ts, 1.0, {'rule': evt.rule_id or 'unknown'})
        else:
            emitter('modsec_allowed', evt.minute_ts, 1.0, {'rule': evt.rule_id or 'unknown'})
        # per-rule counter
        if evt.rule_id:
            emitter(f'modsec_rule_{evt.rule_id}', evt.minute_ts, 1.0, {'ip': evt.client_ip or ''})
