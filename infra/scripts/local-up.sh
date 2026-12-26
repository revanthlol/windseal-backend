#!/usr/bin/env bash
set -euo pipefail

# Boots the full local Windseal ERPNext v16 + n8n stack, creates the site on first run,
# seeds demo data + users, and imports all 6 n8n automation workflows.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${INFRA_DIR}/.." && pwd)"
COMPOSE_FILE="${INFRA_DIR}/compose.local.yaml"
ENV_FILE="${INFRA_DIR}/.env"

if [[ ! -f "${ENV_FILE}" ]]; then
  cp "${INFRA_DIR}/.env.example" "${ENV_FILE}"
  echo "Created ${ENV_FILE} from .env.example."
fi

while IFS='=' read -r k v; do
  [[ -z "$k" || "$k" == \#* ]] && continue
  v="${v%\'}"
  v="${v#\'}"
  export "$k=$v"
done < "${ENV_FILE}"

SITE_NAME="${LOCAL_SITE_NAME:-windseal.localhost}"
ERP_PORT="${LOCAL_ERP_PORT:-8080}"
DB_PASS="${DB_PASSWORD:-admin}"
ADMIN_PASS="${ADMIN_PASSWORD:-admin}"

if ! docker image inspect "${CUSTOM_IMAGE:-windseal-erpnext}:${CUSTOM_TAG:-v16}" >/dev/null 2>&1; then
  echo "Custom image not found; building windseal-erpnext:v16..."
  "${INFRA_DIR}/scripts/build-image.sh" "${CUSTOM_IMAGE:-windseal-erpnext}:${CUSTOM_TAG:-v16}"
fi

docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" up -d

echo "Waiting for backend container..."
until docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T backend \
  bash -lc "test -f sites/common_site_config.json" >/dev/null 2>&1; do
  sleep 2
done

if ! docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T backend \
  bash -lc "test -f sites/${SITE_NAME}/site_config.json" >/dev/null 2>&1; then
  echo "Creating local site ${SITE_NAME} with all 6 apps..."
  docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T backend \
    bench new-site "${SITE_NAME}" \
      --force \
      --mariadb-user-host-login-scope='%' \
      --db-root-password "${DB_PASS}" \
      --admin-password "${ADMIN_PASS}" \
      --install-app erpnext \
      --install-app india_compliance \
      --install-app crm \
      --install-app erpnext_s3_integration \
      --install-app tally_migrator \
      --install-app windseal_core
fi

echo "Running migrations and seeding Windseal demo data..."
docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T backend \
  bench --site "${SITE_NAME}" migrate

docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T backend \
  bench --site "${SITE_NAME}" execute windseal_core.demo.seed_demo_data

echo "Importing n8n workflows..."
for wf in /opt/windseal-n8n/*.json; do
  true
done
docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}" exec -T n8n \
  sh -lc 'n8n import:workflow --separate --input=/opt/windseal-n8n || true; for id in windseal-disk-alert windseal-lead-event windseal-low-stock windseal-overdue-reminder windseal-sync-alert windseal-weekly-digest; do n8n publish:workflow --id="$id" || true; done'

echo "Waiting for http://127.0.0.1:${ERP_PORT}/api/method/windseal_core.api.v1.health.ping..."
for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${ERP_PORT}/api/method/windseal_core.api.v1.health.ping" >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

curl -fsS "http://127.0.0.1:${ERP_PORT}/api/method/windseal_core.api.v1.health.ping"
echo
echo "Local stack ready!"
echo "  ERPNext API: http://127.0.0.1:${ERP_PORT}"
echo "  n8n UI:      http://127.0.0.1:5678"
echo "  Demo login:  admin@windseal.local / windseal-demo"
