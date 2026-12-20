#!/usr/bin/env bash
set -euo pipefail

# Checks root disk usage and posts to n8n alert webhook when >= threshold.
# Cron (every 15 min):
#   */15 * * * * /opt/windseal-backend/infra/scripts/disk-alert.sh

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=/dev/null
source "${INFRA_DIR}/.env"

THRESHOLD="${DISK_ALERT_THRESHOLD:-70}"
WEBHOOK="${DISK_ALERT_WEBHOOK_URL:-}"
USAGE="$(df --output=pcent / | tail -1 | tr -dc '0-9')"
HOST="$(hostname)"

if [[ "${USAGE}" -ge "${THRESHOLD}" ]]; then
  echo "[$(date -Is)] ALERT: Disk usage ${USAGE}% >= ${THRESHOLD}% on ${HOST}"
  if [[ -n "${WEBHOOK}" ]]; then
    curl -fsS -X POST -H "Content-Type: application/json" \
      -d "{\"host\":\"${HOST}\",\"disk_percent\":${USAGE},\"threshold\":${THRESHOLD},\"message\":\"Disk usage hit ${USAGE}% on ${HOST}\"}" \
      "${WEBHOOK}"
  fi
fi
