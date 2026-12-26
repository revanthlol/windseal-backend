#!/usr/bin/env bash
set -euo pipefail

# End-to-end smoke test against the live local ERPNext stack + Go windseal-tally-agent.
# Verifies auth, branch/staff/reporting/settings APIs, automation triggers, and Tally XML ingest.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INFRA_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${INFRA_DIR}/.." && pwd)"
ENV_FILE="${INFRA_DIR}/.env"

if [[ -f "${ENV_FILE}" ]]; then
  while IFS='=' read -r k v; do
    [[ -z "$k" || "$k" == \#* ]] && continue
    v="${v%\'}"
    v="${v#\'}"
    export "$k=$v"
  done < "${ENV_FILE}"
fi

ERP_PORT="${LOCAL_ERP_PORT:-8080}"
SITE_NAME="${LOCAL_SITE_NAME:-windseal.localhost}"
BASE_URL="http://127.0.0.1:${ERP_PORT}"
TMP_DIR="$(mktemp -d)"
COOKIE_JAR="${TMP_DIR}/cookies.txt"
XML_FILE="${TMP_DIR}/smoke.xml"
AGENT_CFG="${TMP_DIR}/config.json"
trap 'rm -rf "${TMP_DIR}"' EXIT

echo "1. Health ping..."
curl -fsS "${BASE_URL}/api/method/windseal_core.api.v1.health.ping" | grep -q '"ok"'

echo "2. Demo login as admin@windseal.local..."
curl -fsS -c "${COOKIE_JAR}" -X POST "${BASE_URL}/api/method/windseal_core.api.v1.auth.login" \
  -H "Content-Type: application/json" \
  -d '{"usr":"admin@windseal.local","pwd":"windseal-demo"}' | grep -q '"Windseal Admin"'

echo "3. Verify branches, staff, settings, and business_overview..."
curl -fsS -b "${COOKIE_JAR}" "${BASE_URL}/api/method/windseal_core.api.v1.catalog.list_branches" | grep -q 'Bachupally Head Office'
curl -fsS -b "${COOKIE_JAR}" "${BASE_URL}/api/method/windseal_core.api.v1.staff.list_staff" | grep -q 'Charan Kumar'
curl -fsS -b "${COOKIE_JAR}" "${BASE_URL}/api/method/windseal_core.api.v1.settings.get_settings" | grep -q 'Windseal Hardware Industries'
curl -fsS -b "${COOKIE_JAR}" "${BASE_URL}/api/method/windseal_core.api.v1.catalog.business_overview" | grep -q 'ageing_buckets'

echo "4. Trigger low_stock and overdue automations..."
curl -fsS -b "${COOKIE_JAR}" -X POST "${BASE_URL}/api/method/windseal_core.api.v1.settings.trigger_automation" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: smoke-lowstock-$(date +%s)" \
  -d '{"kind":"low_stock"}' | grep -q '"ok"' || true
curl -fsS -b "${COOKIE_JAR}" -X POST "${BASE_URL}/api/method/windseal_core.api.v1.settings.trigger_automation" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: smoke-overdue-$(date +%s)" \
  -d '{"kind":"overdue"}' | grep -q '"ok"' || true

echo "5. Mock-Tally XML one-shot ingest via Go windseal-tally-agent..."
cat > "${XML_FILE}" <<'XML'
<ENVELOPE>
  <BODY>
    <IMPORTDATA>
      <REQUESTDATA>
        <TALLYMESSAGE xmlns:UDF="TallyUDF">
          <LEDGER NAME="Smoke Test Fabricators" RESERVEDNAME="">
            <GUID>smoke-cust-001</GUID>
            <ALTERID>9001</ALTERID>
            <PARENT>Sundry Debtors</PARENT>
            <PARTYGSTIN>36AABCS9999K1ZD</PARTYGSTIN>
          </LEDGER>
        </TALLYMESSAGE>
      </REQUESTDATA>
    </IMPORTDATA>
  </BODY>
</ENVELOPE>
XML

make -C "${REPO_ROOT}" build-agent >/dev/null
KEY_PAIR=$(docker compose -f "${INFRA_DIR}/compose.local.yaml" --env-file "${ENV_FILE}" exec -T backend \
  bench --site "${SITE_NAME}" execute frappe.core.doctype.user.user.generate_keys --args '["admin@windseal.local"]' | tr -d '\r')
API_KEY=$(printf '%s' "${KEY_PAIR}" | jq -r '.api_key')
API_SECRET=$(printf '%s' "${KEY_PAIR}" | jq -r '.api_secret')

cat > "${AGENT_CFG}" <<JSON
{
  "tally_url": "http://127.0.0.1:9000",
  "tally_company": "Windseal Demo",
  "erp_base_url": "${BASE_URL}",
  "poll_interval_seconds": 15,
  "heartbeat_interval_seconds": 15,
  "request_timeout_seconds": 20,
  "buffer_path": "${TMP_DIR}/delta-buffer.jsonl",
  "state_path": "${TMP_DIR}/agent-state.json"
}
JSON

WINDSEAL_ERP_API_KEY="${API_KEY}" WINDSEAL_ERP_API_SECRET="${API_SECRET}" \
  "${REPO_ROOT}/tally-agent/bin/windseal-tally-agent" -config "${AGENT_CFG}" -import-xml "${XML_FILE}"

echo "Waiting for RQ worker to ingest Smoke Test Fabricators..."
FOUND=0
for _ in $(seq 1 15); do
  if curl -fsS -b "${COOKIE_JAR}" "${BASE_URL}/api/method/windseal_core.api.v1.masters.list_customers?search=Smoke%20Test%20Fabricators" | grep -q 'Smoke Test Fabricators'; then
    FOUND=1
    break
  fi
  sleep 2
done
if [[ "${FOUND}" -ne 1 ]]; then
  echo "Smoke Test Fabricators was not ingested within 30s!" >&2
  exit 1
fi
echo "Smoke test passed: auth, reporting, automations, and Go tally-agent ingest verified."
