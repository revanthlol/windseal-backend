#!/usr/bin/env bash
set -euo pipefail

# Quarterly backup restore drill (run on a laptop or temporary VPS copy, NEVER production).
# Usage:
#   ./infra/scripts/restore-test.sh <site-name> <path-to-db-backup.sql.gz> [path-to-files.tar]

SITE_NAME="${1:?Usage: restore-test.sh <site-name> <db.sql.gz> [files.tar]}"
DB_DUMP="${2:?Missing database backup archive (.sql.gz)}"
FILES_TAR="${3:-}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
COMPOSE_CMD="docker compose -f ${INFRA_DIR}/frappe_docker/compose.yaml -f ${INFRA_DIR}/compose.override.yaml --env-file ${INFRA_DIR}/.env"

if [[ ! -f "${DB_DUMP}" ]]; then
  echo "Backup file not found: ${DB_DUMP}" >&2
  exit 1
fi

echo "Copying backup into backend container..."
${COMPOSE_CMD} cp "${DB_DUMP}" "backend:/tmp/restore-db.sql.gz"

EXTRA_ARGS=""
if [[ -n "${FILES_TAR}" && -f "${FILES_TAR}" ]]; then
  ${COMPOSE_CMD} cp "${FILES_TAR}" "backend:/tmp/restore-files.tar"
  EXTRA_ARGS="--with-private-files /tmp/restore-files.tar"
fi

echo "Restoring site '${SITE_NAME}'..."
# shellcheck disable=SC2086
${COMPOSE_CMD} exec -T backend bench --site "${SITE_NAME}" restore /tmp/restore-db.sql.gz ${EXTRA_ARGS} --force
${COMPOSE_CMD} exec -T backend bench --site "${SITE_NAME}" migrate
${COMPOSE_CMD} exec -T backend bench --site "${SITE_NAME}" execute windseal_core.api.v1.health.status

echo "Cleaning temporary files inside container..."
${COMPOSE_CMD} exec -T backend rm -f /tmp/restore-db.sql.gz /tmp/restore-files.tar
echo "Restore drill completed successfully."
