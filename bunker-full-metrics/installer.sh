#!/usr/bin/env bash
set -euo pipefail

# installer.sh - idempotent installer for bunkerweb-full-metrics plugin
# Copies the plugin into /opt/bunkerweb/plugins and performs basic checks.

PLUGIN_NAME="bunker-full-metrics"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_DIR="/opt/bunkerweb/plugins/${PLUGIN_NAME}"
REDIS_URL="${FULL_METRICS_REDIS:-redis://localhost:6379/0}"

log() { echo "[installer] $@"; }
err() { echo "[installer][ERROR] $@" >&2; }

# Detect BunkerWeb
if [ ! -d "/opt/bunkerweb" ]; then
  log "/opt/bunkerweb not found. Creating directory (you may need sudo)."
  mkdir -p /opt/bunkerweb/plugins || { err "Failed to create /opt/bunkerweb/plugins"; exit 1; }
fi

# Copy plugin (idempotent)
log "Copying plugin to ${DEST_DIR}"
rm -rf "${DEST_DIR}.tmp" && mkdir -p "${DEST_DIR}.tmp"
cp -r "$SRC_DIR/." "${DEST_DIR}.tmp/"
# use move to be atomic
rm -rf "${DEST_DIR}.old" || true
if [ -d "${DEST_DIR}" ]; then mv "${DEST_DIR}" "${DEST_DIR}.old"; fi
mv "${DEST_DIR}.tmp" "${DEST_DIR}"
log "Plugin copied."

# Verify Redis connectivity
log "Checking Redis connectivity to ${REDIS_URL}"
if command -v redis-cli >/dev/null 2>&1; then
  if echo "PING" | redis-cli -u "${REDIS_URL}" --raw >/dev/null 2>&1; then
    log "Redis reachable via redis-cli"
  else
    err "Redis unreachable via redis-cli. Please ensure Redis is running and reachable at ${REDIS_URL}."
  fi
else
  # fallback: try a python quick check
  python3 - <<PY || { err "Redis check failed (python)"; }
import sys
import redis
try:
    r = redis.from_url("${REDIS_URL}")
    r.ping()
    print('OK')
except Exception as e:
    sys.exit(2)
PY
  if [ $? -eq 0 ]; then log "Redis reachable (python)"; fi
fi

# Optional checks for CrowdSec and ModSecurity
if [ -f "/var/log/crowdsec.log" ]; then
  log "Found CrowdSec log at /var/log/crowdsec.log"
else
  log "CrowdSec log not found at /var/log/crowdsec.log (optional)"
fi

if [ -f "/var/log/modsecurity/audit.log" ]; then
  log "Found ModSecurity audit log at /var/log/modsecurity/audit.log"
else
  log "ModSecurity audit log not found at /var/log/modsecurity/audit.log (optional)"
fi

# Restart BunkerWeb if systemctl service exists
if systemctl list-units --type=service --all | grep -q bunkerweb; then
  log "Restarting bunkerweb service via systemctl"
  sudo systemctl restart bunkerweb && log "bunkerweb restarted"
else
  log "bunkerweb systemd service not found; please restart BunkerWeb manually to load the plugin."
fi

log "Installation complete."
exit 0
