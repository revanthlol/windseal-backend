# Setup & Run Guide (Local + Temporary VPS)

## 1. Local verification (no Docker required)

```bash
make test                  # Python pytest + Go unit tests
make validate              # Validates all JSON, YAML, and shell scripts
make build-agent           # Builds Linux Tally sync agent binary
make build-agent-windows   # Cross-compiles static windseal-tally-agent.exe
```

## 1b. Full local ERPNext + n8n stack (Docker)

```bash
make local-up              # Builds image if needed, boots ERPNext v16 + MariaDB + Redis + n8n, seeds demo & imports 6 n8n workflows
make local-smoke           # Verifies auth, reporting, automations, and Go windseal-tally-agent XML ingest live
```

## 2. Build the ERPNext v16 custom image

Uses upstream `frappe/frappe_docker` (`images/layered/Containerfile`) with `infra/apps.json` (`erpnext`, `india_compliance`, `crm`, `erpnext_s3_integration` v16, `tally_migrator`), then layers local `apps/windseal_core`:

```bash
./infra/scripts/build-image.sh windseal-erpnext:v16
```

## 3. Deploy to temporary VPS (e.g. `ssh ebin`)

```bash
ssh ebin
git clone git@github.com:revanthlol/windseal-backend.git /opt/windseal-backend
cd /opt/windseal-backend

# 1. Harden server (once) — swap, docker log caps, ufw, fail2ban, rclone
./infra/scripts/harden-vps.sh

# 2. Configure environment (never commit .env!)
cp infra/.env.example infra/.env
# Edit infra/.env: ERP_DOMAIN, N8N_DOMAIN, DB_PASSWORD, ADMIN_PASSWORD, N8N_BASIC_AUTH_HASH, S3_REMOTE

# 3. Build image & start stack (single RQ worker: --scale queue-short=0)
./infra/scripts/build-image.sh windseal-erpnext:v16
cd infra
git clone --depth 1 https://github.com/frappe/frappe_docker.git
docker compose -f frappe_docker/compose.yaml -f compose.override.yaml --env-file .env up -d --scale queue-short=0

# 4. Create site & install apps
docker compose -f frappe_docker/compose.yaml -f compose.override.yaml exec backend \
  bench new-site "${ERP_SITE_NAME}" \
    --db-root-password "${DB_PASSWORD}" \
    --admin-password "${ADMIN_PASSWORD}" \
    --install-app erpnext \
    --install-app india_compliance \
    --install-app crm \
    --install-app erpnext_s3_integration \
    --install-app tally_migrator \
    --install-app windseal_core

# 5. Verify health endpoint
curl -fsS "https://${ERP_DOMAIN}/api/method/windseal_core.api.v1.health.ping"
```

## 4. Run the Tally sync agent on the office PC

```powershell
# Copy bin\windseal-tally-agent.exe and config.example.json -> config.json
$env:WINDSEAL_ERP_API_KEY="your_tally_agent_key"
$env:WINDSEAL_ERP_API_SECRET="your_tally_agent_secret"
.\windseal-tally-agent.exe -config config.json
```

Run as a Windows service using `nssm` (or Windows Task Scheduler at startup) once tested.

## 5. Cron jobs on the VPS

```cron
0 2 * * * /opt/windseal-backend/infra/scripts/backup.sh >> /var/log/windseal-backup.log 2>&1
*/15 * * * * /opt/windseal-backend/infra/scripts/disk-alert.sh
0 4 * * 0 /opt/windseal-backend/infra/scripts/weekly-prune.sh >> /var/log/windseal-prune.log 2>&1
```

Import `infra/n8n/disk-alert-workflow.json` into n8n and attach your Telegram/Slack notification node.
