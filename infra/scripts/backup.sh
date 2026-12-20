#!/usr/bin/env bash
set -euo pipefail

# Nightly ERPNext backup -> S3 via rclone, pruning local copies > 2 days.
# Cron (02:00 daily):
#   0 2 * * * /opt/windseal-backend/infra/scripts/backup.sh >> /var/log/windseal-backup.log 2>&1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
# shellcheck source=/dev/null
source "${INFRA_DIR}/.env"

COMPOSE_CMD="docker compose -f ${INFRA_DIR}/frappe_docker/compose.yaml -f ${INFRA_DIR}/compose.override.yaml --env-file ${INFRA_DIR}/.env"
LOCAL_DIR="${BACKUP_LOCAL_DIR:-/var/backups/windseal}"
RETENTION_DAYS="${LOCAL_RETENTION_DAYS:-2}"

mkdir -p "${LOCAL_DIR}"
echo "[$(date -Is)] Starting backup for site ${ERP_SITE_NAME}..."
${COMPOSE_CMD} exec -T backend bench --site "${ERP_SITE_NAME}" backup --with-files

CONTAINER_BACKUP_DIR="/home/frappe/frappe-bench/sites/${ERP_SITE_NAME}/private/backups"
${COMPOSE_CMD} cp "backend:${CONTAINER_BACKUP_DIR}/." "${LOCAL_DIR}/"

rclone copy "${LOCAL_DIR}" "${S3_REMOTE}" --fast-list
find "${LOCAL_DIR}" -type f -mtime +"${RETENTION_DAYS}" -delete

echo "[$(date -Is)] Backup completed and synced to ${S3_REMOTE}."
